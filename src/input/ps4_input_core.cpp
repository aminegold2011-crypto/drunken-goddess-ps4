#include "input/ps4_input_core.hpp"

#include <utility>

namespace dg::input {

Ps4InputBackend::Ps4InputBackend(Ps4PadSource& source, Ps4BackendConfig config)
    : source_(source), config_(config) {}

Ps4InputBackend::~Ps4InputBackend() {
  stop();
}

bool Ps4InputBackend::start() {
  if (started_) {
    return handle_ >= 0;
  }
  started_ = true;
  init_ok_ = false;
  handle_ = -1;
  retry_countdown_ = 0;

  if (!attempt_init()) {
    schedule_retry();
    return false;
  }
  if (!attempt_open()) {
    schedule_retry();
    return false;
  }
  return true;
}

void Ps4InputBackend::stop() {
  if (handle_ >= 0) {
    close_handle();
  }
  started_ = false;
  init_ok_ = false;
  retry_countdown_ = 0;
  has_controller_info_ = false;
}

bool Ps4InputBackend::poll(RawInputFrame& out) {
  out = RawInputFrame{};
  if (!started_) {
    return false;
  }
  ++stats_.polls;

  if (handle_ < 0) {
    if (retry_countdown_ > 0) {
      --retry_countdown_;
    }
    if (retry_countdown_ == 0) {
      if (!init_ok_ && !attempt_init()) {
        schedule_retry();
        return false;
      }
      if (!attempt_open()) {
        schedule_retry();
        return false;
      }
    }
  }
  if (handle_ < 0) {
    return false;
  }

  Ps4PadSample sample;
  const std::int32_t rc = source_.read(handle_, config_.read_api, sample);
  if (rc != 0) {
    ++stats_.read_failures;
    close_handle();
    schedule_retry();
    return false;
  }
  ++stats_.read_ok;

  if (!sample.connected) {
    ++stats_.disconnected_samples;
    close_handle();
    schedule_retry();
    return false;
  }

  out.gamepad = ps4_pad_sample_to_gamepad(sample, config_.layout);
  ++stats_.fresh_frames;
  return true;
}

bool Ps4InputBackend::attempt_init() {
  ++stats_.init_attempts;
  if (source_.init() != 0) {
    ++stats_.init_failures;
    init_ok_ = false;
    return false;
  }
  init_ok_ = true;
  return true;
}

bool Ps4InputBackend::attempt_open() {
  ++stats_.open_attempts;
  const std::int32_t h =
      source_.open(config_.user_id, config_.port_type, config_.index);
  if (h < 0) {
    ++stats_.open_failures;
    handle_ = -1;
    return false;
  }
  handle_ = h;
  retry_countdown_ = 0;
  if (ever_opened_) {
    ++stats_.reconnects;
  } else {
    ever_opened_ = true;
  }

  controller_info_ = Ps4ControllerInfo{};
  has_controller_info_ = false;
  if (config_.query_controller_info) {
    ++stats_.info_queries;
    Ps4ControllerInfo info{};
    if (source_.get_controller_info(handle_, info) == 0) {
      controller_info_ = info;
      has_controller_info_ = true;
    } else {
      ++stats_.info_failures;
    }
  }
  return true;
}

void Ps4InputBackend::close_handle() {
  if (handle_ < 0) {
    return;
  }
  ++stats_.close_calls;
  if (source_.close(handle_) != 0) {
    ++stats_.close_failures;
  }
  handle_ = -1;
  has_controller_info_ = false;
}

void Ps4InputBackend::schedule_retry() {
  retry_countdown_ = config_.retry_interval_frames;
}

Ps4InputSession::Ps4InputSession(Ps4PadSource& source,
                                 Ps4BackendConfig backend_config,
                                 InputConfig input_config,
                                 KeyboardConfig keyboard_config)
    : backend_(source, backend_config),
      input_(input_config, std::move(keyboard_config)) {}

bool Ps4InputSession::poll() {
  RawInputFrame raw;
  const bool fresh = backend_.poll(raw);
  input_.update(raw);
  return fresh;
}

bool Ps4InputSession::poll(double dt_seconds) {
  RawInputFrame raw;
  const bool fresh = backend_.poll(raw);
  input_.update(raw, dt_seconds);
  return fresh;
}

}  // namespace dg::input
