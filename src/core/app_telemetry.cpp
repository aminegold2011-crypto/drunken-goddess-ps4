#include "core/app_telemetry.h"

#include <mutex>
#include <utility>

namespace dg::core {

struct AppTelemetry::LoggerSinkState {
  std::mutex mutex;
  std::shared_ptr<Telemetry> telemetry;
};

AppTelemetry::~AppTelemetry() { shutdown(); }

bool AppTelemetry::initialize(const AppTelemetryOptions& options,
                              std::shared_ptr<Logger> logger,
                              std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  shutdown();
  if (!options.enabled) {
    return true;
  }
  if (options.install_fatal_handler && Telemetry::fatal_handler_installed()) {
    if (error != nullptr) {
      *error = "a telemetry fatal handler is already installed";
    }
    return false;
  }

  TelemetryConfig config;
  config.log_file_path = options.log_file_path.empty()
                             ? default_telemetry_log_path()
                             : options.log_file_path;
  auto telemetry = std::make_shared<Telemetry>(std::move(config));

  if (options.echo_sink) {
    telemetry->set_echo_sink(options.echo_sink);
  } else if (options.echo_to_stderr) {
    telemetry->set_echo_sink(make_stderr_sink());
  }

  // Install the fatal handler before exposing the instance through the logger
  // sink so failures during the rest of startup are captured.
  if (options.install_fatal_handler) {
    std::string handler_error;
    if (!telemetry->install_fatal_handler(&handler_error)) {
      if (error != nullptr) {
        *error = handler_error.empty()
                     ? "failed to install telemetry fatal handler"
                     : std::move(handler_error);
      }
      return false;
    }
    owns_fatal_handler_ = true;
  }

  if (options.attach_logger && logger) {
    auto state = std::make_shared<LoggerSinkState>();
    state->telemetry = telemetry;
    std::weak_ptr<LoggerSinkState> weak_state = state;
    logger->add_sink([weak_state](const LogRecord& record) {
      auto state = weak_state.lock();
      if (!state) {
        return;
      }
      std::shared_ptr<Telemetry> target;
      {
        std::lock_guard<std::mutex> lock(state->mutex);
        target = state->telemetry;
      }
      if (target) {
        target->on_log_record(record);
      }
    });
    logger_sink_ = std::move(state);
  }

  telemetry_ = std::move(telemetry);
  return true;
}

void AppTelemetry::shutdown() {
  if (logger_sink_) {
    // Neutralize the logger sink first: future calls become no-ops and any
    // in-flight call keeps its Telemetry reference alive until it returns.
    std::shared_ptr<LoggerSinkState> state = std::move(logger_sink_);
    std::lock_guard<std::mutex> lock(state->mutex);
    state->telemetry.reset();
  }
  if (telemetry_) {
    telemetry_->flush();
    if (owns_fatal_handler_) {
      telemetry_->uninstall_fatal_handler();
      owns_fatal_handler_ = false;
    }
    telemetry_->close_log_file();
    telemetry_.reset();
  }
}

bool AppTelemetry::log_file_open() const {
  return telemetry_ && telemetry_->log_file_open();
}

std::string AppTelemetry::log_file_path() const {
  return telemetry_ ? telemetry_->log_file_path() : std::string();
}

std::string AppTelemetry::last_file_error() const {
  return telemetry_ ? telemetry_->last_file_error() : std::string();
}

bool AppTelemetry::fatal_handler_installed() const {
  return owns_fatal_handler_ && telemetry_ &&
         Telemetry::fatal_handler_installed();
}

void AppTelemetry::milestone(StartupMilestone milestone) {
  if (telemetry_) {
    (void)telemetry_->milestone(milestone);
  }
}

void AppTelemetry::milestone(std::string_view name) {
  if (telemetry_) {
    (void)telemetry_->milestone(name);
  }
}

void AppTelemetry::log(LogLevel level, std::string_view category,
                       std::string_view message) {
  if (telemetry_) {
    (void)telemetry_->log(level, category, message);
  }
}

void AppTelemetry::record_frame(std::uint64_t duration_nanos) {
  if (telemetry_) {
    telemetry_->record_frame(duration_nanos);
  }
}

void AppTelemetry::log_frame_stats() {
  if (telemetry_) {
    (void)telemetry_->log_frame_stats();
  }
}

void AppTelemetry::set_memory_usage(MemoryCategory category,
                                    std::uint64_t current_bytes) {
  if (telemetry_) {
    telemetry_->set_memory_usage(category, current_bytes);
  }
}

void AppTelemetry::add_memory_usage(MemoryCategory category,
                                    std::int64_t delta_bytes) {
  if (telemetry_) {
    telemetry_->add_memory_usage(category, delta_bytes);
  }
}

void AppTelemetry::log_memory_snapshot() {
  if (telemetry_) {
    (void)telemetry_->log_memory_snapshot();
  }
}

void AppTelemetry::flush() {
  if (telemetry_) {
    telemetry_->flush();
  }
}

}  // namespace dg::core
