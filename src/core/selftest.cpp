#include "core/selftest.h"

#include <chrono>
#include <cstddef>
#include <string>
#include <utility>
#include <vector>

#include "core/cli.h"
#include "core/log.h"
#include "core/version.h"

namespace dg::core {
namespace {

class Checker {
 public:
  void expect(bool condition, std::string message) {
    if (!condition && detail_.empty()) {
      detail_ = std::move(message);
    }
  }

  bool ok() const noexcept { return detail_.empty(); }
  const std::string& detail() const noexcept { return detail_; }
  void reset() { detail_.clear(); }

 private:
  std::string detail_;
};

SelfTestResult run_self_tests_impl(const SelfTestReporter& reporter) {
  SelfTestResult result;
  Checker checker;

  auto report = [&result, &reporter, &checker](std::string_view name) {
    const bool passed = checker.ok();
    if (passed) {
      ++result.passed;
    } else {
      ++result.failed;
    }
    if (reporter) {
      const std::string_view detail = passed ? std::string_view{} : std::string_view(checker.detail());
      reporter(name, passed, detail);
    }
    checker.reset();
  };

  {
    const auto parsed = parse_version("12.34.56");
    checker.expect(parsed.has_value(), "parse_version(\"12.34.56\") did not parse");
    if (parsed.has_value()) {
      checker.expect(*parsed == (Version{12, 34, 56}), "parsed version mismatch");
      checker.expect(format_version(*parsed) == "12.34.56", "format_version round-trip mismatch");
    }
    checker.expect(!parse_version("1.2").has_value(), "parse_version accepted a two-part version");
    checker.expect(!parse_version("1.2.3.4").has_value(), "parse_version accepted four parts");
    checker.expect(!parse_version("1.2.x").has_value(), "parse_version accepted a non-digit");
    report("version.parse_and_format");
  }

  {
    const std::string summary = build_summary();
    checker.expect(summary.find("drunken_goddess") != std::string::npos,
                   "summary missing program name");
    checker.expect(summary.find(version_string()) != std::string::npos, "summary missing version");
    checker.expect(summary.find(platform_name()) != std::string::npos, "summary missing platform");
    checker.expect(summary.find(compiler_name()) != std::string::npos, "summary missing compiler");
    checker.expect(cpp_standard_value() >= 201703L, "C++ standard older than C++17");
    report("version.build_summary");
  }

  {
    checker.expect(std::string(log_level_name(LogLevel::Info)) == "INFO", "log_level_name(Info)");
    checker.expect(std::string(log_level_name(LogLevel::Off)) == "OFF", "log_level_name(Off)");
    const auto parsed = parse_log_level("Debug");
    checker.expect(parsed.has_value() && *parsed == LogLevel::Debug, "parse_log_level(Debug)");
    checker.expect(!parse_log_level("loud").has_value(),
                   "parse_log_level accepted invalid input");
    report("log.level_names");
  }

  {
    const auto epoch = std::chrono::system_clock::time_point{};
    checker.expect(format_timestamp_utc(epoch) == "1970-01-01T00:00:00Z",
                   "UTC epoch formatting");
    LogRecord record;
    record.level = LogLevel::Warn;
    record.category = "core";
    record.message = "hello";
    record.time = epoch;
    checker.expect(format_log_record(record) == "1970-01-01T00:00:00Z [WARN ] core: hello",
                   "log record formatting");
    report("log.timestamp_and_record_format");
  }

  {
    Logger logger(LogLevel::Warn);
    std::vector<LogLevel> captured;
    logger.add_sink([&captured](const LogRecord& record) { captured.push_back(record.level); });
    const auto fixed_time = std::chrono::system_clock::time_point{std::chrono::seconds{1}};
    logger.log(LogLevel::Info, "self", "ignored", fixed_time);
    logger.log(LogLevel::Warn, "self", "kept", fixed_time);
    logger.log(LogLevel::Error, "self", "kept", fixed_time);
    checker.expect(captured.size() == std::size_t{2}, "logger level filtering count");
    checker.expect(!captured.empty() && captured.front() == LogLevel::Warn,
                   "logger first captured level");
    logger.set_min_level(LogLevel::Off);
    logger.log(LogLevel::Fatal, "self", "ignored", fixed_time);
    checker.expect(captured.size() == std::size_t{2}, "logger Off level did not suppress output");
    report("log.logger_filtering");
  }

  {
    const auto self_test = parse_cli({"--self-test"});
    checker.expect(self_test.ok && self_test.options.action == CliAction::SelfTest,
                   "CLI --self-test");
    const auto parsed = parse_cli({"--log-level=debug", "--", "--version"});
    checker.expect(parsed.ok, "CLI --log-level=debug failed to parse");
    if (parsed.ok) {
      checker.expect(parsed.options.log_level == LogLevel::Debug, "CLI log level not Debug");
      checker.expect(parsed.options.passthrough.size() == std::size_t{1} &&
                         parsed.options.passthrough[0] == "--version",
                     "CLI passthrough mismatch");
    }
    const auto unknown = parse_cli({"--nope"});
    checker.expect(!unknown.ok, "CLI accepted unknown option");
    const auto conflict = parse_cli({"--version", "--help"});
    checker.expect(!conflict.ok, "CLI accepted conflicting actions");
    report("cli.parse_actions_and_options");
  }

  {
    const std::string usage = usage_text("drunken_goddess");
    checker.expect(usage.find("--version") != std::string::npos, "usage missing --version");
    checker.expect(usage.find("--self-test") != std::string::npos, "usage missing --self-test");
    checker.expect(usage.find("--log-level") != std::string::npos, "usage missing --log-level");
    report("cli.usage_text");
  }

  return result;
}

}  // namespace

SelfTestResult run_self_tests(const SelfTestReporter& reporter) {
  return run_self_tests_impl(reporter);
}

}  // namespace dg::core
