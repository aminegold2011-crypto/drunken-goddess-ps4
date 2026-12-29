#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/cli.h"
#include "core/log.h"
#include "core/selftest.h"
#include "core/telemetry.h"
#include "core/version.h"
#include "platform/platform.h"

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

  std::unique_ptr<dg::core::Telemetry> telemetry;
  if (options.telemetry_enabled) {
    dg::core::TelemetryConfig telemetry_config;
    telemetry_config.log_file_path = options.telemetry_file.empty()
                                         ? dg::core::default_telemetry_log_path()
                                         : options.telemetry_file;
    telemetry = std::make_unique<dg::core::Telemetry>(std::move(telemetry_config));
    telemetry->attach_to_logger(*logger);
    // Echo telemetry milestones/events to stderr; reuse the logger's stderr
    // sink when possible so both streams share one serialization mutex.
    telemetry->set_echo_sink(options.log_file.empty() ? stderr_sink : dg::core::make_stderr_sink());
    telemetry->install_fatal_handler();
  }
  dg::core::set_default_logger(logger);

  if (telemetry) {
    if (!telemetry->log_file_open()) {
      dg::core::log_warn("telemetry", "cannot open telemetry log file: " +
                                           telemetry->last_file_error());
    }
    telemetry->milestone(dg::core::StartupMilestone::ProcessStart);
  }

  std::string platform_error;
  if (!dg::platform::initialize(&platform_error)) {
    dg::core::log_warn("platform", "platform initialize failed: " + platform_error);
  } else if (telemetry) {
    telemetry->milestone(dg::core::StartupMilestone::PlatformReady);
  }

  dg::core::log_info("app", "drunken_goddess " + dg::core::version_string() + " starting");
  dg::core::log_debug("app", "debug logging enabled");
  if (!options.passthrough.empty()) {
    dg::core::log_info("app",
                       "passthrough arguments: " + std::to_string(options.passthrough.size()));
  }
  dg::core::log_info("app", "runtime skeleton ready (no game content loaded)");
  dg::core::log_info("app", "startup complete");
  if (telemetry) {
    telemetry->milestone(dg::core::StartupMilestone::StartupComplete);
    telemetry->flush();
  }

  dg::platform::shutdown();
  if (telemetry) {
    logger->clear_sinks();
    telemetry->uninstall_fatal_handler();
    telemetry.reset();
  }
  return 0;
}
