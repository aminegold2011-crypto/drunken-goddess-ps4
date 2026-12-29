#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/cli.h"
#include "core/log.h"
#include "core/selftest.h"
#include "core/version.h"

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
    logger->add_sink(dg::core::make_stderr_sink());
  }
  dg::core::set_default_logger(logger);

  dg::core::log_info("app", "drunken_goddess " + dg::core::version_string() + " starting");
  dg::core::log_debug("app", "debug logging enabled");
  if (!options.passthrough.empty()) {
    dg::core::log_info("app",
                       "passthrough arguments: " + std::to_string(options.passthrough.size()));
  }
  dg::core::log_info("app", "runtime skeleton ready (no game content loaded)");
  dg::core::log_info("app", "startup complete");
  return 0;
}
