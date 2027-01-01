#include <cstdint>
#include <string>
#include <vector>

#include "core/cli.h"
#include "test_framework.h"

using namespace dg::core;

TEST_CASE("cli.defaults") {
  const CliParseResult result = parse_cli({});
  REQUIRE(result.ok);
  CHECK(result.error.empty());
  CHECK(result.options.action == CliAction::Run);
  CHECK(result.options.log_level == LogLevel::Info);
  CHECK(result.options.log_file.empty());
  CHECK(result.options.telemetry_enabled);
  CHECK(result.options.telemetry_file.empty());
  CHECK(!result.options.verbose);
  CHECK(result.options.passthrough.empty());
}

TEST_CASE("cli.actions") {
  const auto version = parse_cli({"--version"});
  REQUIRE(version.ok);
  CHECK(version.options.action == CliAction::ShowVersion);

  const auto version_short = parse_cli({"-V"});
  REQUIRE(version_short.ok);
  CHECK(version_short.options.action == CliAction::ShowVersion);

  const auto help = parse_cli({"--help"});
  REQUIRE(help.ok);
  CHECK(help.options.action == CliAction::ShowHelp);

  const auto help_short = parse_cli({"-h"});
  REQUIRE(help_short.ok);
  CHECK(help_short.options.action == CliAction::ShowHelp);

  const auto self_test = parse_cli({"--self-test"});
  REQUIRE(self_test.ok);
  CHECK(self_test.options.action == CliAction::SelfTest);

  const auto conflict = parse_cli({"--version", "--self-test"});
  CHECK(!conflict.ok);
  CHECK(conflict.error.find("conflicting") != std::string::npos);

  const auto repeated = parse_cli({"--version", "--version"});
  CHECK(repeated.ok);
  CHECK(repeated.options.action == CliAction::ShowVersion);

  const auto help_with_verbose = parse_cli({"-v", "--help"});
  REQUIRE(help_with_verbose.ok);
  CHECK(help_with_verbose.options.action == CliAction::ShowHelp);
  CHECK(help_with_verbose.options.verbose);
}

TEST_CASE("cli.log_options") {
  const auto debug_long = parse_cli({"--log-level", "debug"});
  REQUIRE(debug_long.ok);
  CHECK(debug_long.options.log_level == LogLevel::Debug);

  const auto debug_eq = parse_cli({"--log-level=WARN"});
  REQUIRE(debug_eq.ok);
  CHECK(debug_eq.options.log_level == LogLevel::Warn);

  const auto verbose = parse_cli({"-v"});
  REQUIRE(verbose.ok);
  CHECK(verbose.options.verbose);
  CHECK(verbose.options.log_level == LogLevel::Debug);

  const auto quiet = parse_cli({"--quiet"});
  REQUIRE(quiet.ok);
  CHECK(quiet.options.log_level == LogLevel::Off);

  const auto order = parse_cli({"-v", "--log-level", "error"});
  REQUIRE(order.ok);
  CHECK(order.options.log_level == LogLevel::Error);

  const auto log_file = parse_cli({"--log-file", "out.log"});
  REQUIRE(log_file.ok);
  CHECK_EQ(log_file.options.log_file, "out.log");

  const auto log_file_eq = parse_cli({"--log-file=logs/run.log"});
  REQUIRE(log_file_eq.ok);
  CHECK_EQ(log_file_eq.options.log_file, "logs/run.log");
}

TEST_CASE("cli.telemetry_options") {
  const auto default_on = parse_cli({});
  REQUIRE(default_on.ok);
  CHECK(default_on.options.telemetry_enabled);
  CHECK(default_on.options.telemetry_file.empty());

  const auto file_space = parse_cli({"--telemetry-file", "logs/t.log"});
  REQUIRE(file_space.ok);
  CHECK(file_space.options.telemetry_enabled);
  CHECK_EQ(file_space.options.telemetry_file, "logs/t.log");

  const auto file_eq = parse_cli({"--telemetry-file=build/telemetry.log"});
  REQUIRE(file_eq.ok);
  CHECK(file_eq.options.telemetry_enabled);
  CHECK_EQ(file_eq.options.telemetry_file, "build/telemetry.log");

  const auto disabled = parse_cli({"--no-telemetry"});
  REQUIRE(disabled.ok);
  CHECK(!disabled.options.telemetry_enabled);
  CHECK(disabled.options.telemetry_file.empty());

  const auto both_conflict =
      parse_cli({"--no-telemetry", "--telemetry-file", "x.log"});
  CHECK(!both_conflict.ok);
  CHECK(both_conflict.error.find("conflicting") != std::string::npos);

  const auto reverse_conflict =
      parse_cli({"--telemetry-file=x.log", "--no-telemetry"});
  CHECK(!reverse_conflict.ok);
  CHECK(reverse_conflict.error.find("conflicting") != std::string::npos);

  const auto missing_value = parse_cli({"--telemetry-file"});
  CHECK(!missing_value.ok);
  CHECK(missing_value.error.find("missing value") != std::string::npos);

  const auto empty_value = parse_cli({"--telemetry-file="});
  CHECK(!empty_value.ok);
  CHECK(empty_value.error.find("missing value") != std::string::npos);

  const std::string usage = usage_text("drunken_goddess");
  CHECK(usage.find("--telemetry-file") != std::string::npos);
  CHECK(usage.find("--no-telemetry") != std::string::npos);
}

TEST_CASE("cli.device_harness_options") {
  const auto defaults = parse_cli({});
  REQUIRE(defaults.ok);
  CHECK(!defaults.options.simulate_fatal);
  CHECK(!defaults.options.console_commands_check);
  CHECK_EQ(defaults.options.max_frames, static_cast<std::uint64_t>(0));

  const auto fatal = parse_cli({"--simulate-fatal", "--telemetry-file", "f.log"});
  REQUIRE(fatal.ok);
  CHECK(fatal.options.simulate_fatal);
  CHECK(!fatal.options.console_commands_check);
  CHECK_EQ(fatal.options.telemetry_file, "f.log");

  const auto console = parse_cli({"--console-commands-check", "--log-file", "c.log"});
  REQUIRE(console.ok);
  CHECK(console.options.console_commands_check);
  CHECK(!console.options.simulate_fatal);
  CHECK_EQ(console.options.log_file, "c.log");

  const auto max_space = parse_cli({"--max-frames", "600"});
  REQUIRE(max_space.ok);
  CHECK_EQ(max_space.options.max_frames, static_cast<std::uint64_t>(600));

  const auto max_eq = parse_cli({"--max-frames=60"});
  REQUIRE(max_eq.ok);
  CHECK_EQ(max_eq.options.max_frames, static_cast<std::uint64_t>(60));

  const auto max_missing = parse_cli({"--max-frames"});
  CHECK(!max_missing.ok);
  CHECK(max_missing.error.find("missing value") != std::string::npos);

  const auto max_zero = parse_cli({"--max-frames=0"});
  CHECK(!max_zero.ok);
  CHECK(max_zero.error.find("invalid --max-frames") != std::string::npos);

  const auto max_bad = parse_cli({"--max-frames", "12x"});
  CHECK(!max_bad.ok);
  CHECK(max_bad.error.find("invalid --max-frames") != std::string::npos);

  const auto conflict =
      parse_cli({"--console-commands-check", "--simulate-fatal"});
  CHECK(!conflict.ok);
  CHECK(conflict.error.find("conflicting") != std::string::npos);

  const std::string usage = usage_text("drunken_goddess");
  CHECK(usage.find("wave-5") != std::string::npos);
  CHECK(usage.find("clean-room") == std::string::npos);
  CHECK(usage.find("--simulate-fatal") != std::string::npos);
  CHECK(usage.find("--console-commands-check") != std::string::npos);
  CHECK(usage.find("--max-frames") != std::string::npos);
}

TEST_CASE("cli.errors_and_passthrough") {
  const auto unknown = parse_cli({"--bogus"});
  CHECK(!unknown.ok);
  CHECK(unknown.error.find("unknown option") != std::string::npos);

  const auto missing_level = parse_cli({"--log-level"});
  CHECK(!missing_level.ok);
  CHECK(missing_level.error.find("missing value") != std::string::npos);

  const auto missing_file = parse_cli({"--log-file"});
  CHECK(!missing_file.ok);
  CHECK(missing_file.error.find("missing value") != std::string::npos);

  const auto empty_level = parse_cli({"--log-level="});
  CHECK(!empty_level.ok);
  CHECK(empty_level.error.find("missing value") != std::string::npos);

  const auto empty_file = parse_cli({"--log-file="});
  CHECK(!empty_file.ok);
  CHECK(empty_file.error.find("missing value") != std::string::npos);

  const auto bad_level = parse_cli({"--log-level", "loud"});
  CHECK(!bad_level.ok);
  CHECK(bad_level.error.find("invalid log level") != std::string::npos);

  const auto passthrough =
      parse_cli({"--log-level", "info", "--", "--version", "-x", "file.dat"});
  REQUIRE(passthrough.ok);
  CHECK(passthrough.options.action == CliAction::Run);
  REQUIRE(passthrough.options.passthrough.size() == static_cast<std::size_t>(3));
  CHECK_EQ(passthrough.options.passthrough[0], "--version");
  CHECK_EQ(passthrough.options.passthrough[1], "-x");
  CHECK_EQ(passthrough.options.passthrough[2], "file.dat");

  const auto positional = parse_cli({"run", "level-1"});
  REQUIRE(positional.ok);
  REQUIRE(positional.options.passthrough.size() == static_cast<std::size_t>(2));
  CHECK_EQ(positional.options.passthrough[0], "run");
  CHECK_EQ(positional.options.passthrough[1], "level-1");

  const auto self_test_arg = parse_cli({"--", "--self-test"});
  REQUIRE(self_test_arg.ok);
  CHECK(self_test_arg.options.action == CliAction::Run);
  REQUIRE(self_test_arg.options.passthrough.size() == static_cast<std::size_t>(1));
  CHECK_EQ(self_test_arg.options.passthrough[0], "--self-test");

  const auto dash_positional = parse_cli({"-"});
  REQUIRE(dash_positional.ok);
  REQUIRE(dash_positional.options.passthrough.size() == static_cast<std::size_t>(1));
  CHECK_EQ(dash_positional.options.passthrough[0], "-");
}

TEST_CASE("cli.usage_text") {
  const std::string usage = usage_text("drunken_goddess");
  CHECK(usage.find("Usage: drunken_goddess") != std::string::npos);
  CHECK(usage.find("--help") != std::string::npos);
  CHECK(usage.find("--version") != std::string::npos);
  CHECK(usage.find("--self-test") != std::string::npos);
  CHECK(usage.find("--log-level") != std::string::npos);
  CHECK(usage.find("--log-file") != std::string::npos);
  CHECK(usage.find("passthrough") != std::string::npos);
}
