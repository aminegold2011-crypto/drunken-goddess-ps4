#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/app_telemetry.h"
#include "core/cli.h"
#include "core/log.h"
#include "core/selftest.h"
#include "core/telemetry.h"
#include "core/version.h"
#include "platform/fatal.h"
#include "platform/platform.h"
#include "ps4_app/device_markers.h"
#include "runtime/runtime_app.h"

namespace {

std::vector<std::string> collect_arguments(int argc, char** argv) {
  std::vector<std::string> args;
  if (argc > 1) {
    args.reserve(static_cast<std::size_t>(argc - 1));
  }
  for (int i = 1; i < argc; ++i) {
    if (argv[i] != nullptr) {
      args.emplace_back(argv[i]);
    }
  }
  return args;
}

int run_self_test_mode() {
  const dg::core::SelfTestResult result = dg::core::run_self_tests(
      [](std::string_view name, bool passed, std::string_view detail) {
        std::cout << "  [" << (passed ? "PASS" : "FAIL") << "] " << name;
        if (!passed && !detail.empty()) {
          std::cout << " -- " << detail;
        }
        std::cout << '\n';
      });
  std::cout << "self-test " << (result.ok() ? "passed" : "failed") << ": " << result.passed << "/"
            << result.total() << " checks\n";
  return result.ok() ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
  const char* program = (argc > 0 && argv[0] != nullptr) ? argv[0] : "drunken_goddess";
  const dg::core::CliParseResult parsed = dg::core::parse_cli(collect_arguments(argc, argv));
  if (!parsed.ok) {
    std::cerr << "error: " << parsed.error << "\n\n" << dg::core::usage_text(program);
    return 2;
  }

  const dg::core::CliOptions& options = parsed.options;
  switch (options.action) {
    case dg::core::CliAction::ShowHelp:
      std::cout << dg::core::usage_text(program);
      return 0;
    case dg::core::CliAction::ShowVersion:
      std::cout << dg::core::build_summary() << '\n';
      return 0;
    case dg::core::CliAction::SelfTest:
      return run_self_test_mode();
    case dg::core::CliAction::Run:
      break;
  }

  if (options.console_commands_check) {
    // Device harness mode (p29): runs the console command checks before any
    // logger/telemetry owner exists and prints/logs the canonical marker.
    return dg::ps4app::run_console_commands_check_cli(options.log_file);
  }

  auto logger = std::make_shared<dg::core::Logger>(options.log_level);
  const dg::core::LogSink stderr_sink = dg::core::make_stderr_sink();
  if (!options.log_file.empty()) {
    auto file = std::make_shared<std::ofstream>(options.log_file, std::ios::out | std::ios::app);
    if (!*file) {
      std::cerr << "error: cannot open log file: " << options.log_file << '\n';
      return 1;
    }
    const dg::core::LogSink stream_sink = dg::core::make_stream_sink(*file);
    logger->add_sink([file, stream_sink](const dg::core::LogRecord& record) {
      stream_sink(record);
    });
  } else {
    logger->add_sink(stderr_sink);
  }

  // Narrow app-init hook shared with dg_headless_loop and the future runtime
  // shell / PS4 entry point: default-on telemetry, logger sink, stderr echo and
  // fatal handler installation.
  dg::core::AppTelemetry telemetry;
  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = options.telemetry_enabled;
  telemetry_options.log_file_path = options.telemetry_file;
  // Reuse the logger's stderr sink so both streams share one serialization
  // mutex; telemetry echo stays on stderr even when --log-file is used.
  telemetry_options.echo_sink = stderr_sink;
  std::string telemetry_error;
  if (!telemetry.initialize(telemetry_options, logger, &telemetry_error)) {
    std::cerr << "warning: telemetry disabled: " << telemetry_error << '\n';
  }
  dg::core::set_default_logger(logger);

  if (telemetry.enabled()) {
    if (!telemetry.log_file_open()) {
      dg::core::log_warn("telemetry", "cannot open telemetry log file: " +
                                           telemetry.last_file_error());
    }
    telemetry.milestone(dg::core::StartupMilestone::ProcessStart);
  }

  std::string platform_error;
  if (!dg::platform::initialize(&platform_error)) {
    dg::core::log_warn("platform", "platform initialize failed: " + platform_error);
  } else {
    telemetry.milestone(dg::core::StartupMilestone::PlatformReady);
  }

  dg::core::log_info("app", "drunken_goddess " + dg::core::version_string() + " starting");
  if (options.simulate_fatal) {
    // Fatal-path fixture (p29): use the installed handler + telemetry sink.
    // Run with a dedicated --telemetry-file so crash evidence is never mixed
    // into the normal session log.
    dg::core::log_info("app", "simulating fatal error (--simulate-fatal)");
    telemetry.flush();
    dg::platform::fatalError(dg::ps4app::kSimulatedFatalMessage);
  }
  dg::core::log_debug("app", "debug logging enabled");
  if (!options.passthrough.empty()) {
    dg::core::log_info("app",
                       "passthrough arguments: " + std::to_string(options.passthrough.size()));
  }
  // Drive the real recovered host runtime session (localization, BootFlow,
  // input, audio cue runtime, renderer and deterministic trace) instead of
  // exiting after startup logging. This is the same dg::app runtime used by
  // the dg_runtime executable and its host tests.
  dg::app::AppOptions runtime_options;
  runtime_options.telemetry_enabled = options.telemetry_enabled;
  runtime_options.telemetry_file = options.telemetry_file;
  const dg::app::RuntimeRunResult runtime = dg::app::run_runtime_session(
      runtime_options, telemetry.enabled() ? telemetry.telemetry() : nullptr);
  dg::core::log_info(
      "app",
      "runtime session ticks=" + std::to_string(runtime.ticks_run) +
          " final_state=" + runtime.final_state +
          " boot_title_reached=" + (runtime.boot_title_reached ? "1" : "0") +
          " score=" + std::to_string(runtime.score) +
          " framebuffer_sha256=" + runtime.framebuffer_sha256);
  if (!runtime.ok) {
    dg::core::log_error("app", "runtime session failed: " + runtime.error);
  }
  dg::core::log_info("app", "startup complete");
  telemetry.milestone(dg::core::StartupMilestone::StartupComplete);
  telemetry.flush();

  dg::platform::shutdown();
  telemetry.shutdown();
  return runtime.ok ? 0 : (runtime.exit_code != 0 ? runtime.exit_code : 1);
}
