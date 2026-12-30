// Narrow app-init hook for runtime telemetry (task s13).
//
// AppTelemetry bundles the process-wide pieces an application entry point
// needs around the s07 telemetry module:
//   * creates dg::core::Telemetry pointed at the default
//     <logDir>/telemetry.log (or an explicit --telemetry-file path);
//   * attaches a lifetime-safe record sink to the application Logger so
//     normal log records are captured in telemetry.log;
//   * echoes generated telemetry records (MILESTONE/FRAME_STATS/MEMORY) to
//     stderr (GoldHEN Klog on PS4) unless a custom echo sink is supplied;
//   * installs the process-wide dg::platform fatal handler so fatal crashes
//     append and flush a "[FATAL] crash: FATAL message=..." record;
//   * forwards milestone/frame/memory calls and tears everything down in
//     shutdown() (also called by the destructor).
//
// Entry points (src/main.cpp, dg_headless_loop, the future r11 runtime shell
// and s12 PS4 entry point) use the same hook:
//
//   auto logger = std::make_shared<dg::core::Logger>(dg::core::LogLevel::Info);
//   logger->add_sink(dg::core::make_stderr_sink());
//   dg::core::AppTelemetry telemetry;
//   dg::core::AppTelemetryOptions options;
//   options.enabled = cli.telemetry_enabled;      // false for --no-telemetry
//   options.log_file_path = cli.telemetry_file;   // empty => default path
//   std::string error;
//   if (!telemetry.initialize(options, logger, &error)) { /* warning */ }
//   dg::core::set_default_logger(logger);
//   telemetry.milestone(dg::core::StartupMilestone::ProcessStart);
//   // ... platform/package/title/interactive phases ...
//   telemetry.milestone(dg::core::StartupMilestone::StartupComplete);
//   telemetry.flush();
//   telemetry.shutdown();
//
// Call initialize() as early as possible in app startup (before platform
// initialization) and shutdown() last. No-op when options.enabled is false.
// Only one AppTelemetry/Telemetry instance can own the platform fatal handler
// per process; initialize() returns false if another owner already installed
// it, leaving this hook disabled.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <string_view>

#include "core/log.h"
#include "core/telemetry.h"

namespace dg::core {

struct AppTelemetryOptions {
  // When false every method is a no-op and no file/handler/logger sink is
  // created (matches --no-telemetry).
  bool enabled = true;
  // Empty selects default_telemetry_log_path() (<logDir>/telemetry.log).
  std::string log_file_path;
  // Echo generated telemetry records to stderr (Klog-visible) when echo_sink
  // is empty.
  bool echo_to_stderr = true;
  // Optional explicit echo sink (for example the app's shared stderr sink or
  // a test capture sink). Takes precedence over echo_to_stderr.
  LogSink echo_sink;
  // Install the process-wide dg::platform fatal handler. initialize() fails
  // if another Telemetry instance already owns it.
  bool install_fatal_handler = true;
  // Capture records emitted through the supplied Logger into telemetry.log.
  bool attach_logger = true;
};

class AppTelemetry {
 public:
  AppTelemetry() = default;
  ~AppTelemetry();

  AppTelemetry(const AppTelemetry&) = delete;
  AppTelemetry& operator=(const AppTelemetry&) = delete;

  // Initializes the hook (shutting down any previous state first). Returns
  // false only when options.enabled is true and fatal-handler installation
  // fails; *error then explains why and the hook stays disabled. A telemetry
  // log file that cannot be opened is non-fatal: initialize() still returns
  // true and callers can inspect log_file_open()/last_file_error().
  bool initialize(const AppTelemetryOptions& options,
                  std::shared_ptr<Logger> logger = nullptr,
                  std::string* error = nullptr);

  // Flushes the log, uninstalls the fatal handler, neutralizes the logger
  // sink and releases the Telemetry instance. Idempotent; safe even if the
  // Logger outlives this object.
  void shutdown();

  bool enabled() const noexcept { return telemetry_ != nullptr; }
  Telemetry* telemetry() noexcept { return telemetry_.get(); }
  const Telemetry* telemetry() const noexcept { return telemetry_.get(); }

  bool log_file_open() const;
  std::string log_file_path() const;
  std::string last_file_error() const;
  bool fatal_handler_installed() const;

  // Telemetry forwarders; all are no-ops when disabled.
  void milestone(StartupMilestone milestone);
  void milestone(std::string_view name);
  void log(LogLevel level, std::string_view category, std::string_view message);
  void record_frame(std::uint64_t duration_nanos);
  void log_frame_stats();
  void set_memory_usage(MemoryCategory category, std::uint64_t current_bytes);
  void add_memory_usage(MemoryCategory category, std::int64_t delta_bytes);
  void log_memory_snapshot();
  void flush();

 private:
  struct LoggerSinkState;

  std::shared_ptr<LoggerSinkState> logger_sink_;
  std::shared_ptr<Telemetry> telemetry_;
  bool owns_fatal_handler_ = false;
};

}  // namespace dg::core
