#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "core/log.h"

namespace dg::core {

enum class CliAction {
  Run,
  ShowHelp,
  ShowVersion,
  SelfTest,
};

struct CliOptions {
  CliAction action = CliAction::Run;
  LogLevel log_level = LogLevel::Info;
  std::string log_file;
  // Runtime telemetry (task s07) is enabled by default and appends to
  // <logDir>/telemetry.log; --telemetry-file overrides the path and
  // --no-telemetry disables the on-disk telemetry log.
  bool telemetry_enabled = true;
  std::string telemetry_file;
  // PS4/device harness switches (task p29): --simulate-fatal exercises the
  // installed fatal handler/telemetry record path; --console-commands-check
  // runs the offline console command checks and prints the canonical
  // `console_commands: RESULT ...` marker; --max-frames bounds the runtime
  // frame loop (0 = run until system termination).
  bool simulate_fatal = false;
  bool console_commands_check = false;
  std::uint64_t max_frames = 0;
  bool verbose = false;
  std::vector<std::string> passthrough;
};

struct CliParseResult {
  bool ok = false;
  CliOptions options;
  std::string error;
};

// Pure command-line parser. `args` excludes argv[0].
CliParseResult parse_cli(const std::vector<std::string>& args);
std::string usage_text(std::string_view program_name);

}  // namespace dg::core
