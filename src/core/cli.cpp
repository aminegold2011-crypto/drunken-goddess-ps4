#include "core/cli.h"

#include <utility>

namespace dg::core {
namespace {

constexpr std::string_view kLogLevelPrefix = "--log-level=";
constexpr std::string_view kLogFilePrefix = "--log-file=";
constexpr std::string_view kTelemetryFilePrefix = "--telemetry-file=";

}  // namespace

CliParseResult parse_cli(const std::vector<std::string>& args) {
  CliParseResult result;
  CliOptions options;

  auto fail = [&result](std::string message) -> CliParseResult {
    result.ok = false;
    result.error = std::move(message);
    return result;
  };
  auto set_action = [&result, &options](CliAction action, const std::string& flag) -> bool {
    if (options.action != CliAction::Run && options.action != action) {
      result.ok = false;
      result.error = "conflicting action option: " + flag;
      return false;
    }
    options.action = action;
    return true;
  };

  bool end_of_options = false;
  bool saw_telemetry_file = false;
  bool saw_no_telemetry = false;
  for (std::size_t i = 0; i < args.size(); ++i) {
    const std::string& arg = args[i];
    if (end_of_options) {
      options.passthrough.push_back(arg);
      continue;
    }
    if (arg == "--") {
      end_of_options = true;
      continue;
    }
    if (arg == "-h" || arg == "--help") {
      if (!set_action(CliAction::ShowHelp, arg)) {
        return result;
      }
      continue;
    }
    if (arg == "-V" || arg == "--version") {
      if (!set_action(CliAction::ShowVersion, arg)) {
        return result;
      }
      continue;
    }
    if (arg == "--self-test") {
      if (!set_action(CliAction::SelfTest, arg)) {
        return result;
      }
      continue;
    }
    if (arg == "-v" || arg == "--verbose") {
      options.verbose = true;
      options.log_level = LogLevel::Debug;
      continue;
    }
    if (arg == "-q" || arg == "--quiet") {
      options.log_level = LogLevel::Off;
      continue;
    }
    if (arg == "--log-level" || arg.rfind(kLogLevelPrefix, 0) == 0) {
      std::string value;
      if (arg == "--log-level") {
        if (i + 1 >= args.size()) {
          return fail("missing value for --log-level");
        }
        value = args[++i];
      } else {
        value = arg.substr(kLogLevelPrefix.size());
      }
      if (value.empty()) {
        return fail("missing value for --log-level");
      }
      const std::optional<LogLevel> level = parse_log_level(value);
      if (!level.has_value()) {
        return fail("invalid log level: " + value);
      }
      options.log_level = *level;
      continue;
    }
    if (arg == "--log-file" || arg.rfind(kLogFilePrefix, 0) == 0) {
      std::string value;
      if (arg == "--log-file") {
        if (i + 1 >= args.size()) {
          return fail("missing value for --log-file");
        }
        value = args[++i];
      } else {
        value = arg.substr(kLogFilePrefix.size());
      }
      if (value.empty()) {
        return fail("missing value for --log-file");
      }
      options.log_file = value;
      continue;
    }
    if (arg == "--no-telemetry") {
      if (saw_telemetry_file) {
        return fail("conflicting options: --telemetry-file and --no-telemetry");
      }
      saw_no_telemetry = true;
      options.telemetry_enabled = false;
      options.telemetry_file.clear();
      continue;
    }
    if (arg == "--telemetry-file" || arg.rfind(kTelemetryFilePrefix, 0) == 0) {
      if (saw_no_telemetry) {
        return fail("conflicting options: --telemetry-file and --no-telemetry");
      }
      std::string value;
      if (arg == "--telemetry-file") {
        if (i + 1 >= args.size()) {
          return fail("missing value for --telemetry-file");
        }
        value = args[++i];
      } else {
        value = arg.substr(kTelemetryFilePrefix.size());
      }
      if (value.empty()) {
        return fail("missing value for --telemetry-file");
      }
      saw_telemetry_file = true;
      options.telemetry_enabled = true;
      options.telemetry_file = value;
      continue;
    }
    if (arg == "--replay" || arg == "--save-root" ||
        arg.rfind("--replay=", 0) == 0 || arg.rfind("--save-root=", 0) == 0) {
      // PS4 runtime pass-through options (task p27): preserved verbatim in
      // passthrough for the PS4 entry point (src/ps4_app/ps4_entry.cpp).
      options.passthrough.push_back(arg);
      if (arg == "--replay" || arg == "--save-root") {
        if (i + 1 >= args.size()) {
          return fail("missing value for " + arg);
        }
        options.passthrough.push_back(args[++i]);
      } else if (arg.back() == '=') {
        return fail("missing value for " + arg.substr(0, arg.size() - 1));
      }
      continue;
    }
    if (arg.size() > 1 && arg[0] == '-') {
      return fail("unknown option: " + arg);
    }
    options.passthrough.push_back(arg);
  }

  result.ok = true;
  result.options = std::move(options);
  return result;
}

std::string usage_text(std::string_view program_name) {
  std::string out;
  out += "Usage: ";
  out += program_name;
  out += " [options] [--] [args...]\n\n";
  out += "Drunken Goddess Reflux - clean-room PS4 port runtime skeleton.\n\n";
  out += "Options:\n";
  out += "  -h, --help             Show this help and exit\n";
  out += "  -V, --version          Show version and build information and exit\n";
  out += "      --self-test        Run built-in core self-tests and exit\n";
  out += "  -v, --verbose          Enable debug logging (same as --log-level debug)\n";
  out += "  -q, --quiet            Disable logging (same as --log-level off)\n";
  out += "      --log-level LEVEL  Log level: trace, debug, info, warn, error, fatal, off\n";
  out += "      --log-file PATH    Append logs to PATH instead of stderr\n";
  out += "      --telemetry-file PATH  Append telemetry to PATH (implies telemetry)\n";
  out += "      --no-telemetry     Disable the runtime telemetry log file\n";
  out += "      --replay PATH      PS4 runtime: replay input from a .dgrp/.json file\n";
  out += "      --save-root PATH   PS4 runtime: override the persistent save root\n";
  out += "  --                     Treat all remaining arguments as passthrough\n";
  return out;
}

}  // namespace dg::core
