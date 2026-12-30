// Unit tests for the s13 narrow app telemetry hook (AppTelemetry).
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "core/app_telemetry.h"
#include "core/log.h"
#include "core/telemetry.h"
#include "platform/paths.h"
#include "platform/timer.h"
#include "test_framework.h"

using namespace dg::core;

namespace {

int& tempCounter() {
  static int counter = 0;
  return counter;
}

std::string temp_log_path(const std::string& tag) {
  const std::string dir = dg::platform::pathJoin(
      dg::platform::tempDirectory(), "dgps4_app_telemetry_tests");
  return dg::platform::pathJoin(
      dir, tag + "_" + std::to_string(++tempCounter()) + "_" +
               std::to_string(dg::platform::monotonicNanos()) + ".log");
}

std::string read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

int count_newlines(const std::string& text) {
  int count = 0;
  for (const char ch : text) {
    if (ch == '\n') {
      ++count;
    }
  }
  return count;
}

bool contains(const std::string& haystack, const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

void remove_file(const std::string& path) { std::remove(path.c_str()); }

}  // namespace

TEST_CASE("app_telemetry.initialize_attaches_logger_and_echo") {
  const std::string path = temp_log_path("init");
  remove_file(path);

  auto logger = std::make_shared<Logger>(LogLevel::Info);
  std::vector<LogRecord> echoed;
  AppTelemetryOptions options;
  options.enabled = true;
  options.log_file_path = path;
  options.echo_to_stderr = false;
  options.echo_sink = [&echoed](const LogRecord& record) { echoed.push_back(record); };
  options.install_fatal_handler = true;
  options.attach_logger = true;

  AppTelemetry telemetry;
  std::string error = "stale";
  REQUIRE(telemetry.initialize(options, logger, &error));
  CHECK(error.empty());
  CHECK(telemetry.enabled());
  CHECK(telemetry.telemetry() != nullptr);
  CHECK(telemetry.log_file_open());
  CHECK_EQ(telemetry.log_file_path(), dg::platform::normalizePath(path));
  CHECK(telemetry.last_file_error().empty());
  CHECK(telemetry.fatal_handler_installed());
  CHECK(Telemetry::fatal_handler_installed());

  telemetry.milestone(StartupMilestone::ProcessStart);
  logger->log(LogLevel::Info, "app", "hello app");
  telemetry.milestone(StartupMilestone::StartupComplete);
  telemetry.flush();

  const std::string contents = read_file(path);
  CHECK(contains(contents, "telemetry: MILESTONE name=process_start seq=1 "));
  CHECK(contains(contents, "telemetry: MILESTONE name=startup_complete seq=2 "));
  CHECK(contains(contents, "[INFO ] app: hello app"));
  CHECK_EQ(count_newlines(contents), 3);
  CHECK(contents.find('\r') == std::string::npos);

  REQUIRE(echoed.size() == 2);
  const std::string first_echo = format_log_record(echoed[0]);
  const std::string second_echo = format_log_record(echoed[1]);
  CHECK(contains(first_echo, "telemetry: MILESTONE name=process_start seq=1 "));
  CHECK(contains(second_echo, "telemetry: MILESTONE name=startup_complete seq=2 "));

  telemetry.shutdown();
  CHECK(!telemetry.enabled());
  CHECK(!telemetry.log_file_open());
  CHECK(!telemetry.fatal_handler_installed());
  CHECK(!Telemetry::fatal_handler_installed());
  // The logger may outlive the hook: its sink stays inert and safe.
  logger->log(LogLevel::Info, "app", "after shutdown");
  telemetry.shutdown();  // idempotent
  CHECK_EQ(count_newlines(read_file(path)), 3);
  remove_file(path);
}

TEST_CASE("app_telemetry.disabled_is_noop") {
  const std::string path = temp_log_path("disabled");
  remove_file(path);

  auto logger = std::make_shared<Logger>(LogLevel::Info);
  const std::size_t sinks_before = logger->sink_count();
  std::vector<LogRecord> echoed;
  AppTelemetryOptions options;
  options.enabled = false;
  options.log_file_path = path;
  options.echo_to_stderr = false;
  options.echo_sink = [&echoed](const LogRecord& record) { echoed.push_back(record); };

  AppTelemetry telemetry;
  std::string error = "stale";
  REQUIRE(telemetry.initialize(options, logger, &error));
  CHECK(error.empty());
  CHECK(!telemetry.enabled());
  CHECK(telemetry.telemetry() == nullptr);
  CHECK(!telemetry.log_file_open());
  CHECK(telemetry.log_file_path().empty());
  CHECK(telemetry.last_file_error().empty());
  CHECK(!telemetry.fatal_handler_installed());

  telemetry.milestone(StartupMilestone::ProcessStart);
  telemetry.milestone("custom");
  telemetry.log(LogLevel::Info, "custom", "ignored");
  telemetry.record_frame(16666667ULL);
  telemetry.log_frame_stats();
  telemetry.set_memory_usage(MemoryCategory::Textures, 4096);
  telemetry.add_memory_usage(MemoryCategory::Runtime, 128);
  telemetry.log_memory_snapshot();
  telemetry.flush();
  telemetry.shutdown();

  CHECK(!dg::platform::fileExists(path));
  CHECK_EQ(logger->sink_count(), sinks_before);
  CHECK(echoed.empty());
  CHECK(!Telemetry::fatal_handler_installed());
}

TEST_CASE("app_telemetry.fatal_handler_conflict_and_crash_record") {
  const std::string app_path = temp_log_path("fatal_app");
  const std::string raw_path = temp_log_path("fatal_raw");
  remove_file(app_path);
  remove_file(raw_path);

  TelemetryConfig raw_config;
  raw_config.log_file_path = raw_path;
  Telemetry raw(raw_config);
  REQUIRE(raw.log_file_open());
  REQUIRE(raw.install_fatal_handler());

  AppTelemetryOptions options;
  options.enabled = true;
  options.log_file_path = app_path;
  options.echo_to_stderr = false;
  options.install_fatal_handler = true;
  options.attach_logger = false;

  AppTelemetry telemetry;
  std::string error;
  CHECK(!telemetry.initialize(options, nullptr, &error));
  CHECK(!error.empty());
  CHECK(error.find("already installed") != std::string::npos);
  CHECK(!telemetry.enabled());
  CHECK(!dg::platform::fileExists(app_path));
  CHECK(Telemetry::fatal_handler_installed());

  CHECK(raw.handle_fatal_message("raw boom"));
  CHECK(contains(read_file(raw_path),
                 "[FATAL] crash: FATAL message=raw boom"));
  raw.uninstall_fatal_handler();
  CHECK(!Telemetry::fatal_handler_installed());

  error = "stale";
  REQUIRE(telemetry.initialize(options, nullptr, &error));
  CHECK(error.empty());
  REQUIRE(telemetry.enabled());
  CHECK(telemetry.fatal_handler_installed());

  REQUIRE(telemetry.telemetry() != nullptr);
  CHECK(telemetry.telemetry()->handle_fatal_message("boom\nsecond line"));
  const std::string contents = read_file(app_path);
  CHECK(contains(contents,
                 "[FATAL] crash: FATAL message=boom\\nsecond line"));
  CHECK_EQ(count_newlines(contents), 1);
  CHECK(!contents.empty() && contents.back() == '\n');

  telemetry.shutdown();
  CHECK(!Telemetry::fatal_handler_installed());
  remove_file(app_path);
  remove_file(raw_path);
}

TEST_CASE("app_telemetry.frame_memory_and_log_forwarders") {
  const std::string path = temp_log_path("forwarders");
  remove_file(path);

  std::vector<LogRecord> echoed;
  AppTelemetryOptions options;
  options.enabled = true;
  options.log_file_path = path;
  options.echo_to_stderr = false;
  options.echo_sink = [&echoed](const LogRecord& record) { echoed.push_back(record); };
  options.install_fatal_handler = true;
  options.attach_logger = false;

  AppTelemetry telemetry;
  std::string error;
  REQUIRE(telemetry.initialize(options, nullptr, &error));
  CHECK(error.empty());
  REQUIRE(telemetry.enabled());

  telemetry.record_frame(16666667ULL);
  telemetry.record_frame(16666667ULL);
  telemetry.record_frame(20000000ULL);
  telemetry.set_memory_usage(MemoryCategory::Textures, 1024);
  telemetry.set_memory_usage(MemoryCategory::Runtime, 512);
  telemetry.log(LogLevel::Info, "custom", "hello\nworld");
  telemetry.log_frame_stats();
  telemetry.log_memory_snapshot();
  telemetry.flush();

  const std::string contents = read_file(path);
  CHECK(contains(contents,
                 "telemetry: FRAME_STATS frames=3 window=3 mean_ms=17.778 "
                 "min_ms=16.667 p50_ms=16.667 p95_ms=20.000 p99_ms=20.000 "
                 "max_ms=20.000 fps=56.25 over_budget=1 budget_ms=16.667"));
  CHECK(contains(contents, "custom: hello\\nworld"));
  CHECK(contains(contents,
                 "telemetry: MEMORY_TOTAL current_bytes=1536 peak_bytes=1536"));
  CHECK(contains(contents,
                 "telemetry: MEMORY category=runtime current_bytes=512 peak_bytes=512"));
  CHECK(contains(contents,
                 "telemetry: MEMORY category=textures current_bytes=1024 peak_bytes=1024"));
  CHECK_EQ(echoed.size(), std::size_t{5});

  telemetry.shutdown();
  CHECK(!Telemetry::fatal_handler_installed());
  remove_file(path);
}
