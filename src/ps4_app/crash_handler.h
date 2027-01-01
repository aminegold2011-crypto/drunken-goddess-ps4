// PS4 crash/exception handler and crash-report writer (fix02).
//
// The original shipping Windows build installs SEH exception handlers
// (LaunchWindowsStartup.ExceptionHandler, 0x1444639E0/0x1444636C0 in the
// shipping exe) and parses -crashreports / -noexceptionhandler; the p95 PS4
// entry had no process-wide crash hook at all, so a crash on console left only
// whatever reached Klog. This module adds:
//
//   * a bounded, dependency-free crash report writer producing
//     <report_dir>/crash-<unix>-<pid>.txt plus a one-line [CRASH] row in
//     <report_dir>/crash.log;
//   * a CrashHandler that installs std::terminate (uncaught C++ exception) and
//     fatal signal handlers (SIGABRT/SIGSEGV/SIGFPE/SIGILL/SIGBUS where
//     available). On a crash the handler writes the report (trying
//     report_dir then fallback_report_dir), mirrors "[FATAL] crash ..." to
//     stderr (Klog on PS4), forwards the message to the bound
//     dg::core::Telemetry fatal hook so telemetry.log records a [FATAL] crash
//     line, then terminates the process with exit code 3;
//   * an explicit handleFatal(CrashReport) entry for non-signal fatal paths and
//     host tests;
//   * a last-checkpoint string updated by the entry at startup milestones and
//     included in every report.
//
// The signal path uses only static buffers + stdio (no allocation) so it is
// safe to call from a fatal signal; std::terminate may allocate strings for
// the exception detail. The writer is best-effort: stdio/fopen are not
// strictly async-signal-safe on every libc, which is documented rather than
// hidden. This module has no PS4 SDK dependency and is built/tested on host.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

namespace dg::core {
class Telemetry;
}

namespace dg::ps4app {

// PS4 default crash report locations (persistent /data first, /temp0 fallback).
inline constexpr const char* kPs4CrashReportDirDefault =
    "/data/DrunkenGoddessReflux/crash";
inline constexpr const char* kPs4CrashReportDirFallback =
    "/temp0/DrunkenGoddessReflux/crash";

struct CrashReport {
  // "uncaught-exception", "signal", "fatal", ...
  std::string kind = "unknown";
  // Single-line description (exception type/what() or signal name/number).
  std::string detail;
  // Build/version string (dg::core::build_summary()/version_string()).
  std::string version;
  // Active log/telemetry file paths, if any (context for the console).
  std::string log_file;
  std::string telemetry_file;
  // Last recorded startup/runtime checkpoint.
  std::string checkpoint;
  // Filled from the wall clock when empty/zero.
  std::string timestamp_utc;
  std::uint64_t timestamp_unix = 0;
};

struct CrashReportPaths {
  std::string directory;
  std::string report_file;
  std::string index_file;
};

// Canonical name for a signal number ("SIGABRT", "SIGSEGV", ...); unknown
// values produce "SIG?".
const char* crashSignalName(int signal_number) noexcept;

// Deterministic multi-line report body (schema dg.ps4-crash-report/1).
std::string formatCrashReport(const CrashReport& report);

// Creates `report_dir` when missing, writes the unique report file
// (crash-<unix>-<pid>.txt, with -N suffix if that name already exists) and
// appends a "[CRASH] ..." row to crash.log. Returns false with *error when the
// directory or report file cannot be written (out_paths is filled when the
// report file was written).
bool writeCrashReport(const std::string& report_dir, const CrashReport& report,
                      CrashReportPaths* out_paths = nullptr,
                      std::string* error = nullptr);

struct CrashHandlerOptions {
  // Empty -> kPs4CrashReportDirDefault.
  std::string report_dir;
  // Empty -> kPs4CrashReportDirFallback.
  std::string fallback_report_dir;
  // Optional telemetry instance receiving handle_fatal_message() on a crash.
  // Must outlive the installed handler.
  dg::core::Telemetry* telemetry = nullptr;
  std::string version;
  std::string log_file;
  std::string telemetry_file;
};

// Process-wide terminate + fatal signal handler (one active installation at a
// time). Idempotent install; restore() reinstates the previous handlers.
class CrashHandler {
 public:
  CrashHandler();
  ~CrashHandler();

  CrashHandler(const CrashHandler&) = delete;
  CrashHandler& operator=(const CrashHandler&) = delete;

  // Installs the handlers and prepares the report directories. Returns false
  // with *error when neither report_dir nor fallback_report_dir can be
  // created/written; no handler is installed in that case.
  bool install(const CrashHandlerOptions& options, std::string* error = nullptr);
  void restore();
  bool installed() const noexcept { return installed_; }

  // Updates the checkpoint included in crash reports. Safe to call often.
  void setCheckpoint(const std::string& checkpoint);

  // Writes a crash report for `report` (missing context fields are filled
  // from the installed options/checkpoint), mirrors to stderr, records the
  // telemetry fatal message and exits with `exit_code`. Never returns.
  [[noreturn]] void handleFatal(CrashReport report, int exit_code = 3);

  // Installed handler entry points (also callable directly by host tests).
  [[noreturn]] static void handleTerminate();
  [[noreturn]] static void handleSignal(int signal_number);

 private:
  bool installed_ = false;
  CrashHandlerOptions options_;
};

}  // namespace dg::ps4app
