// Wave-5 device marker contract helpers (task p29).
//
// Canonical marker formatters and real offline checks for the PS4 runtime
// entry. The wire format is consumed by scripts/ps4/device/device_run.py and
// telemetry_check.py and documented in analysis/ps4/device_markers.json
// (task p82). Every formatter emits a payload that is logged with
// dg::core::log_info(category, payload), yielding
//   <UTC> [INFO ] <category>: <payload>
// in both the application log and the telemetry log (AppTelemetry logger
// sink). PASS payloads never contain the token "failed"; failure payloads use
// the contracted "RESULT FAIL reason=<token>" shape.
//
// This module is SDK-free and built on host and PS4 targets so the exact
// formatter/check code can be unit-tested offline. Console-only evidence is
// still required before any gate is marked PASS in release sign-off.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>

namespace dg::ps4app {

// Canonical marker categories (log record category -> "<category>: <payload>").
inline constexpr const char* kAudioMarkerCategory = "audio";
inline constexpr const char* kPadMarkerCategory = "pad";
inline constexpr const char* kVideoMarkerCategory = "video";
inline constexpr const char* kSavesMarkerCategory = "saves";
inline constexpr const char* kConsoleCommandsMarkerCategory = "console_commands";
inline constexpr const char* kCleanupMarkerCategory = "cleanup";

// Simulated fatal message used by `--simulate-fatal` (PS4 entry and host CLI).
inline constexpr const char* kSimulatedFatalMessage =
    "simulated fatal: --simulate-fatal";

// Makes a single safe reason token for "RESULT FAIL reason=<token>":
// non-empty, no whitespace/control/separator bytes, at most 96 chars.
std::string sanitize_marker_reason(std::string_view reason);

// ---- audio (gate 4) --------------------------------------------------------
// Pass contract: token-boundary keys open=true running=true sampleRate=48000
// channels=2 deviceErrors=0 and no "audio: RESULT FAIL" / non-zero
// deviceErrors. Fail payload repeats the actual observed fields.
struct AudioMarkerObservation {
  bool open = false;
  bool running = false;
  std::uint32_t sample_rate = 0;
  std::uint32_t channels = 0;
  std::uint64_t device_errors = 0;
  std::uint64_t blocks_submitted = 0;
  std::uint64_t frames_submitted = 0;
  // Non-empty forces RESULT FAIL (for example "open-failed", "start-failed").
  std::string fail_reason;
};

bool audio_marker_passed(const AudioMarkerObservation& observation) noexcept;
// Payload without the "audio: " category prefix.
std::string format_audio_marker(const AudioMarkerObservation& observation);

// ---- pad (gate 6) ----------------------------------------------------------
// Pass contract: "pad: RESULT PASS"; a fresh hardware sample was consumed.
struct PadMarkerObservation {
  bool ready = false;
  bool connected = false;
  std::uint64_t polls = 0;
  std::uint64_t fresh_frames = 0;
  // Non-empty forces RESULT FAIL (for example "no-pad-polls").
  std::string fail_reason;
};

bool pad_marker_passed(const PadMarkerObservation& observation) noexcept;
// Payload without the "pad: " category prefix.
std::string format_pad_marker(const PadMarkerObservation& observation);

// ---- video (gate 5) --------------------------------------------------------
// Pass contract: "video: RESULT PASS" plus a valid captures/video* file.
// "uploaded_frames" / "upload_failures" deliberately avoid the substring
// "failed" so the evaluator fail pattern "video:.*failed" cannot fire on PASS.
struct VideoMarkerObservation {
  bool playing = false;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint64_t uploads = 0;
  std::uint64_t uploaded_frames = 0;
  std::uint64_t upload_failures = 0;
  std::string fail_reason;
};

bool video_marker_passed(const VideoMarkerObservation& observation) noexcept;
// Payload without the "video: " category prefix.
std::string format_video_marker(const VideoMarkerObservation& observation);

// ---- saves (gate 7) --------------------------------------------------------
// Pass contract: "saves: RESULT PASS" (or "save: RESULT PASS"); no
// "saves: RESULT FAIL" / "saves:.*failed".
struct SavesMarkerObservation {
  bool roundtrip_ok = false;
  bool recovery_ok = false;
  // Non-empty forces RESULT FAIL.
  std::string fail_reason;
};

bool saves_marker_passed(const SavesMarkerObservation& observation) noexcept;
// Payload without the "saves: " category prefix.
std::string format_saves_marker(const SavesMarkerObservation& observation);
// Full canonical line including the "saves: " prefix (identical to the log
// record emitted with category "saves" and the payload above).
std::string format_saves_line(const SavesMarkerObservation& observation);

// ---- console_commands (gate 9) --------------------------------------------
// Full canonical line: "console_commands: RESULT PASS --version --help
// --self-test --telemetry-file --no-telemetry --log-file" or
// "console_commands: RESULT FAIL reason=<token>".
std::string format_console_commands_payload(bool passed,
                                            std::string_view reason = {});
std::string format_console_commands_line(bool passed,
                                         std::string_view reason = {});

// ---- cleanup (gate 10) -----------------------------------------------------
// Pass contract: "cleanup: RESULT PASS" after real teardown verified each
// owned subsystem released.
struct CleanupMarkerObservation {
  bool audio_closed = false;
  bool pad_closed = false;
  bool video_closed = false;
  bool renderer_closed = false;
  // Non-empty forces RESULT FAIL.
  std::string fail_reason;
};

bool cleanup_marker_passed(const CleanupMarkerObservation& observation) noexcept;
// Payload without the "cleanup: " category prefix.
std::string format_cleanup_marker(const CleanupMarkerObservation& observation);

// ---- console command checks (gate 9 helper) -------------------------------
struct ConsoleCommandsCheckResult {
  bool passed = false;
  // Safe reason token for the FAIL marker when !passed.
  std::string reason;
  // Human-readable detail (never embedded in the canonical PASS marker).
  std::string detail;
  // Per-flag outcomes (true = checked OK).
  bool version_ok = false;
  bool help_ok = false;
  bool self_test_ok = false;
  bool telemetry_file_ok = false;
  bool no_telemetry_ok = false;
  bool log_file_ok = false;
};

// Exercises the real core CLI parser/self-test/logger/telemetry hooks against
// scratch files under `scratch_dir`:
//   --version, --help, --self-test, --telemetry-file, --no-telemetry,
//   --log-file, plus the --telemetry-file/--no-telemetry conflict rule.
// Does not install a persistent telemetry owner (AppTelemetry is shut down),
// does not touch the real save/log roots, and removes its scratch files.
ConsoleCommandsCheckResult run_console_commands_checks(
    const std::string& scratch_dir);

// Runs the checks under <platform temp>/dg_console_commands_check, prints the
// canonical `console_commands: ...` line to stdout and, when log_file is
// non-empty, appends the same marker as a timestamped log record there.
// Returns 0 on PASS, 1 on FAIL.
int run_console_commands_check_cli(const std::string& log_file);

// ---- saves offline round-trip + recovery check (gate 7 helper) -------------
struct SavesSelfCheckResult {
  bool passed = false;
  bool roundtrip_ok = false;
  bool recovery_ok = false;
  std::string reason;
  std::string detail;
};

// Runs the real PersistenceService save slot lifecycle in an isolated scratch
// root: create slot 0, save, reload and compare; save again (rotates the
// previous primary to .bak), corrupt the primary file, then verify
// load_slot(0) quarantines the corrupt primary and recovers the backup
// (LoadStatus::RecoveredFromBackup) with the first save's values intact.
// Scratch slot artifacts are deleted afterwards; user slots are never touched.
SavesSelfCheckResult run_saves_self_check(const std::string& scratch_root);

// ---- memory telemetry helpers ---------------------------------------------
// Returns the byte size of `path` when it can be opened as a regular file, or
// 0 when unknown. Used for the executable memory category from the real
// executable/eboot file.
std::uint64_t measure_file_bytes(const std::string& path);

}  // namespace dg::ps4app
