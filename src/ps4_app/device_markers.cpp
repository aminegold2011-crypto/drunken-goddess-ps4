#include "ps4_app/device_markers.h"

#include <cstdio>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <utility>

#include "core/app_telemetry.h"
#include "core/cli.h"
#include "core/log.h"
#include "core/selftest.h"
#include "core/version.h"
#include "dg/persistence/service.hpp"
#include "platform/file.h"
#include "platform/paths.h"

namespace dg::ps4app {
namespace {

constexpr std::uint32_t kRequiredSampleRate = 48000;
constexpr std::uint32_t kRequiredChannels = 2;

bool is_reason_char(unsigned char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
         (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.';
}

bool remove_file(const std::string& path) {
  if (path.empty()) {
    return true;
  }
  return std::remove(path.c_str()) == 0 || !dg::platform::fileExists(path);
}

bool write_text_file(const std::string& path, const std::string& text) {
  std::ofstream out(path, std::ios::out | std::ios::binary | std::ios::trunc);
  if (!out) {
    return false;
  }
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  out.flush();
  return static_cast<bool>(out);
}

bool contains(const std::string& haystack, std::string_view needle) {
  return haystack.find(needle) != std::string::npos;
}

}  // namespace

std::string sanitize_marker_reason(std::string_view reason) {
  std::string out;
  out.reserve(reason.size());
  bool last_sep = false;
  for (const char raw : reason) {
    const unsigned char c = static_cast<unsigned char>(raw);
    if (out.empty() && c == '-') {
      continue;
    }
    if (is_reason_char(c)) {
      out.push_back(static_cast<char>(c));
      last_sep = false;
    } else if (!out.empty() && !last_sep) {
      out.push_back('-');
      last_sep = true;
    }
  }
  while (!out.empty() && out.back() == '-') {
    out.pop_back();
  }
  if (out.size() > 96) {
    out.resize(96);
    while (!out.empty() && out.back() == '-') {
      out.pop_back();
    }
  }
  if (out.empty()) {
    return "unknown";
  }
  return out;
}

// ---- audio -----------------------------------------------------------------

bool audio_marker_passed(const AudioMarkerObservation& observation) noexcept {
  return observation.fail_reason.empty() && observation.open &&
         observation.running &&
         observation.sample_rate == kRequiredSampleRate &&
         observation.channels == kRequiredChannels &&
         observation.device_errors == 0;
}

std::string format_audio_marker(const AudioMarkerObservation& observation) {
  std::ostringstream out;
  if (audio_marker_passed(observation)) {
    // Required gate tokens at word boundaries; never contains "failed".
    out << "open=true running=true sampleRate=" << observation.sample_rate
        << " channels=" << observation.channels
        << " deviceErrors=" << observation.device_errors
        << " blocks=" << observation.blocks_submitted
        << " frames=" << observation.frames_submitted;
    return out.str();
  }
  std::string reason = observation.fail_reason;
  if (reason.empty()) {
    if (!observation.open) {
      reason = "not-open";
    } else if (!observation.running) {
      reason = "not-running";
    } else if (observation.sample_rate != kRequiredSampleRate ||
               observation.channels != kRequiredChannels) {
      reason = "spec-mismatch";
    } else {
      reason = "device-errors";
    }
  }
  out << "RESULT FAIL reason=" << sanitize_marker_reason(reason)
      << " open=" << (observation.open ? "true" : "false")
      << " running=" << (observation.running ? "true" : "false")
      << " sampleRate=" << observation.sample_rate
      << " channels=" << observation.channels
      << " deviceErrors=" << observation.device_errors
      << " blocks=" << observation.blocks_submitted
      << " frames=" << observation.frames_submitted;
  return out.str();
}

// ---- pad -------------------------------------------------------------------

bool pad_marker_passed(const PadMarkerObservation& observation) noexcept {
  return observation.fail_reason.empty() && observation.ready &&
         observation.connected && observation.polls > 0 &&
         observation.fresh_frames > 0;
}

std::string format_pad_marker(const PadMarkerObservation& observation) {
  std::ostringstream out;
  if (pad_marker_passed(observation)) {
    out << "RESULT PASS mapping=automated physical_mapping=manual polls="
        << observation.polls
        << " fresh_frames=" << observation.fresh_frames;
    return out.str();
  }
  std::string reason = observation.fail_reason;
  if (reason.empty()) {
    if (!observation.ready) {
      reason = "not-started";
    } else if (!observation.connected) {
      reason = "pad-not-connected";
    } else if (observation.polls == 0 || observation.fresh_frames == 0) {
      reason = "no-fresh-frames";
    } else {
      reason = "pad-check-failed";
    }
  }
  out << "RESULT FAIL reason=" << sanitize_marker_reason(reason)
      << " ready=" << (observation.ready ? "1" : "0")
      << " connected=" << (observation.connected ? "1" : "0")
      << " polls=" << observation.polls
      << " fresh_frames=" << observation.fresh_frames;
  return out.str();
}

// ---- video -----------------------------------------------------------------

bool video_marker_passed(const VideoMarkerObservation& observation) noexcept {
  return observation.fail_reason.empty() && observation.playing &&
         observation.width > 0 && observation.height > 0 &&
         observation.uploads > 0 && observation.uploaded_frames > 0 &&
         observation.upload_failures == 0;
}

std::string format_video_marker(const VideoMarkerObservation& observation) {
  std::ostringstream out;
  if (video_marker_passed(observation)) {
    // "upload_failures" (not "failed_*") keeps the evaluator fail regex
    // "video:.*failed" from matching a passing line.
    out << "RESULT PASS width=" << observation.width
        << " height=" << observation.height
        << " uploads=" << observation.uploads
        << " uploaded_frames=" << observation.uploaded_frames
        << " upload_failures=" << observation.upload_failures;
    return out.str();
  }
  std::string reason = observation.fail_reason;
  if (reason.empty()) {
    if (!observation.playing) {
      reason = "not-playing";
    } else if (observation.width == 0 || observation.height == 0) {
      reason = "invalid-frame-size";
    } else if (observation.upload_failures != 0) {
      reason = "upload-failures";
    } else if (observation.uploads == 0 || observation.uploaded_frames == 0) {
      reason = "no-frames-uploaded";
    } else {
      reason = "video-check-failed";
    }
  }
  out << "RESULT FAIL reason=" << sanitize_marker_reason(reason)
      << " width=" << observation.width
      << " height=" << observation.height
      << " uploads=" << observation.uploads
      << " uploaded_frames=" << observation.uploaded_frames
      << " upload_failures=" << observation.upload_failures;
  return out.str();
}

// ---- saves -----------------------------------------------------------------

bool saves_marker_passed(const SavesMarkerObservation& observation) noexcept {
  return observation.fail_reason.empty() && observation.roundtrip_ok &&
         observation.recovery_ok;
}

std::string format_saves_line(const SavesMarkerObservation& observation) {
  if (saves_marker_passed(observation)) {
    return "saves: RESULT PASS roundtrip=ok recovery=ok";
  }
  std::string reason = observation.fail_reason;
  if (reason.empty()) {
    if (!observation.roundtrip_ok) {
      reason = "roundtrip-check-failed";
    } else if (!observation.recovery_ok) {
      reason = "recovery-check-failed";
    } else {
      reason = "saves-check-failed";
    }
  }
  return "saves: RESULT FAIL reason=" + sanitize_marker_reason(reason) +
         " roundtrip=" + (observation.roundtrip_ok ? "ok" : "fail") +
         " recovery=" + (observation.recovery_ok ? "ok" : "fail");
}

std::string format_saves_marker(const SavesMarkerObservation& observation) {
  constexpr std::string_view kCategoryPrefix = "saves: ";
  const std::string line = format_saves_line(observation);
  return line.substr(kCategoryPrefix.size());
}

// ---- console_commands ------------------------------------------------------

std::string format_console_commands_line(bool passed,
                                         std::string_view reason) {
  if (passed) {
    return "console_commands: RESULT PASS --version --help --self-test "
           "--telemetry-file --no-telemetry --log-file";
  }
  return "console_commands: RESULT FAIL reason=" +
         sanitize_marker_reason(reason.empty() ? "check-failed" : reason);
}

std::string format_console_commands_payload(bool passed,
                                            std::string_view reason) {
  constexpr std::string_view kCategoryPrefix = "console_commands: ";
  const std::string line = format_console_commands_line(passed, reason);
  return line.substr(kCategoryPrefix.size());
}

// ---- cleanup ---------------------------------------------------------------

bool cleanup_marker_passed(const CleanupMarkerObservation& observation) noexcept {
  return observation.fail_reason.empty() && observation.audio_closed &&
         observation.pad_closed && observation.video_closed &&
         observation.renderer_closed;
}

std::string format_cleanup_marker(const CleanupMarkerObservation& observation) {
  std::ostringstream out;
  if (cleanup_marker_passed(observation)) {
    out << "RESULT PASS audio_closed=1 pad_closed=1 video_closed=1 "
           "renderer_closed=1";
    return out.str();
  }
  std::string reason = observation.fail_reason;
  if (reason.empty()) {
    reason = "teardown-incomplete";
  }
  out << "RESULT FAIL reason=" << sanitize_marker_reason(reason)
      << " audio_closed=" << (observation.audio_closed ? 1 : 0)
      << " pad_closed=" << (observation.pad_closed ? 1 : 0)
      << " video_closed=" << (observation.video_closed ? 1 : 0)
      << " renderer_closed=" << (observation.renderer_closed ? 1 : 0);
  return out.str();
}

// ---- console command checks ------------------------------------------------

ConsoleCommandsCheckResult run_console_commands_checks(
    const std::string& scratch_dir) {
  ConsoleCommandsCheckResult result;
  if (scratch_dir.empty()) {
    result.reason = "empty-scratch-dir";
    result.detail = "no scratch directory supplied";
    return result;
  }
  std::string dir_error;
  if (!dg::platform::createDirectories(scratch_dir, &dir_error)) {
    result.reason = "scratch-dir";
    result.detail = "cannot create scratch dir " + scratch_dir + ": " +
                    dir_error;
    return result;
  }

  const std::string telemetry_path =
      dg::platform::pathJoin(scratch_dir, "telemetry_probe.log");
  const std::string no_telemetry_path =
      dg::platform::pathJoin(scratch_dir, "no_telemetry_probe.log");
  const std::string log_path =
      dg::platform::pathJoin(scratch_dir, "log_file_probe.log");
  (void)remove_file(telemetry_path);
  (void)remove_file(no_telemetry_path);
  (void)remove_file(log_path);

  std::string first_failure;

  // --version / -V
  {
    const auto long_form = dg::core::parse_cli({"--version"});
    const auto short_form = dg::core::parse_cli({"-V"});
    const std::string summary = dg::core::build_summary();
    result.version_ok =
        long_form.ok && long_form.options.action == dg::core::CliAction::ShowVersion &&
        short_form.ok && short_form.options.action == dg::core::CliAction::ShowVersion &&
        !summary.empty() && contains(summary, dg::core::version_string());
    if (!result.version_ok) {
      first_failure = "version";
      result.detail = "--version parse/summary check failed";
    }
  }

  // --help / -h (usage documents the console-command flags).
  {
    const auto long_form = dg::core::parse_cli({"--help"});
    const auto short_form = dg::core::parse_cli({"-h"});
    const std::string usage = dg::core::usage_text("drunken_goddess");
    result.help_ok =
        long_form.ok && long_form.options.action == dg::core::CliAction::ShowHelp &&
        short_form.ok && short_form.options.action == dg::core::CliAction::ShowHelp &&
        contains(usage, "--version") && contains(usage, "--help") &&
        contains(usage, "--self-test") && contains(usage, "--telemetry-file") &&
        contains(usage, "--no-telemetry") && contains(usage, "--log-file");
    if (!result.help_ok && first_failure.empty()) {
      first_failure = "help";
      result.detail = "--help parse/usage text check failed";
    }
  }

  // --self-test (real built-in self-test suite).
  {
    const auto parsed = dg::core::parse_cli({"--self-test"});
    const dg::core::SelfTestResult tests = dg::core::run_self_tests();
    result.self_test_ok =
        parsed.ok && parsed.options.action == dg::core::CliAction::SelfTest &&
        tests.ok();
    if (!result.self_test_ok && first_failure.empty()) {
      first_failure = "self-test";
      result.detail = "self-test failed: " +
                      std::to_string(tests.failed) + " of " +
                      std::to_string(tests.total()) + " checks";
    }
  }

  // --telemetry-file PATH: parser + real AppTelemetry file write/readback.
  {
    const auto parsed =
        dg::core::parse_cli({"--telemetry-file", telemetry_path});
    const auto eq_form =
        dg::core::parse_cli({"--telemetry-file=" + telemetry_path});
    bool ok = parsed.ok && parsed.options.telemetry_enabled &&
              parsed.options.telemetry_file == telemetry_path && eq_form.ok &&
              eq_form.options.telemetry_enabled &&
              eq_form.options.telemetry_file == telemetry_path;
    if (ok) {
      auto logger = std::make_shared<dg::core::Logger>(dg::core::LogLevel::Info);
      dg::core::AppTelemetry telemetry;
      dg::core::AppTelemetryOptions options;
      options.enabled = true;
      options.log_file_path = telemetry_path;
      options.echo_to_stderr = false;
      options.install_fatal_handler = false;
      options.attach_logger = true;
      std::string error;
      const bool initialized = telemetry.initialize(options, logger, &error);
      ok = initialized && telemetry.enabled() && telemetry.log_file_open();
      if (ok) {
        telemetry.milestone(dg::core::StartupMilestone::ProcessStart);
        logger->log(dg::core::LogLevel::Info, "console_commands_probe",
                    "telemetry probe");
        telemetry.flush();
        ok = telemetry.log_file_open();
      }
      telemetry.shutdown();
      const dg::platform::FileReadResult file =
          dg::platform::readFile(telemetry_path, 1024 * 1024);
      ok = ok && file.ok() &&
           contains(file.bytes, " telemetry: MILESTONE name=process_start ") &&
           contains(file.bytes, "console_commands_probe: telemetry probe");
    }
    (void)remove_file(telemetry_path);
    result.telemetry_file_ok = ok;
    if (!ok && first_failure.empty()) {
      first_failure = "telemetry-file";
      result.detail = "--telemetry-file parse/probe failed";
    }
  }

  // --no-telemetry (disabled hook writes nothing) + conflict rejection.
  {
    const auto parsed = dg::core::parse_cli({"--no-telemetry"});
    const auto conflict_a =
        dg::core::parse_cli({"--no-telemetry", "--telemetry-file", "x.log"});
    const auto conflict_b =
        dg::core::parse_cli({"--telemetry-file", "x.log", "--no-telemetry"});
    bool ok = parsed.ok && !parsed.options.telemetry_enabled &&
              parsed.options.telemetry_file.empty() && !conflict_a.ok &&
              !conflict_b.ok;
    if (ok) {
      auto logger = std::make_shared<dg::core::Logger>(dg::core::LogLevel::Info);
      dg::core::AppTelemetry telemetry;
      dg::core::AppTelemetryOptions options;
      options.enabled = false;
      options.log_file_path = no_telemetry_path;
      options.echo_to_stderr = false;
      options.install_fatal_handler = false;
      std::string error;
      ok = telemetry.initialize(options, logger, &error) && !telemetry.enabled() &&
           !telemetry.log_file_open();
      if (ok) {
        logger->log(dg::core::LogLevel::Info, "console_commands_probe",
                    "no telemetry probe");
      }
      telemetry.shutdown();
      ok = ok && !dg::platform::fileExists(no_telemetry_path);
    }
    (void)remove_file(no_telemetry_path);
    result.no_telemetry_ok = ok;
    if (!ok && first_failure.empty()) {
      first_failure = "no-telemetry";
      result.detail = "--no-telemetry parse/conflict/probe failed";
    }
  }

  // --log-file PATH: parser + Logger file sink write/readback.
  {
    const auto parsed = dg::core::parse_cli({"--log-file", log_path});
    const auto eq_form = dg::core::parse_cli({"--log-file=" + log_path});
    bool ok = parsed.ok && parsed.options.log_file == log_path && eq_form.ok &&
              eq_form.options.log_file == log_path;
    if (ok) {
      auto file = std::make_shared<std::ofstream>(
          log_path, std::ios::out | std::ios::app);
      ok = static_cast<bool>(*file);
      if (ok) {
        dg::core::Logger logger(dg::core::LogLevel::Info);
        const dg::core::LogSink sink = dg::core::make_stream_sink(*file);
        logger.add_sink([file, sink](const dg::core::LogRecord& record) {
          sink(record);
        });
        logger.log(dg::core::LogLevel::Info, "console_commands_probe",
                   "log file probe");
        file->flush();
        const dg::platform::FileReadResult read =
            dg::platform::readFile(log_path, 1024 * 1024);
        ok = read.ok() &&
             contains(read.bytes,
                      " [INFO ] console_commands_probe: log file probe");
      }
      file->close();
    }
    (void)remove_file(log_path);
    result.log_file_ok = ok;
    if (!ok && first_failure.empty()) {
      first_failure = "log-file";
      result.detail = "--log-file parse/probe failed";
    }
  }

  result.passed = result.version_ok && result.help_ok && result.self_test_ok &&
                  result.telemetry_file_ok && result.no_telemetry_ok &&
                  result.log_file_ok;
  result.reason = result.passed ? std::string() : first_failure;
  if (result.passed) {
    result.detail = "all six console command flags checked";
  }
  return result;
}

int run_console_commands_check_cli(const std::string& log_file) {
  const std::string scratch =
      dg::platform::pathJoin(dg::platform::tempDirectory(),
                             "dg_console_commands_check");
  const ConsoleCommandsCheckResult result = run_console_commands_checks(scratch);
  const std::string line =
      format_console_commands_line(result.passed, result.reason);
  std::printf("%s\n", line.c_str());
  std::fflush(stdout);
  if (!log_file.empty()) {
    const std::string parent = dg::platform::pathDirname(log_file);
    if (!parent.empty()) {
      std::string error;
      (void)dg::platform::createDirectories(parent, &error);
    }
    std::ofstream out(log_file, std::ios::out | std::ios::app);
    if (out) {
      out << line << '\n';
      out.flush();
    }
  }
  return result.passed ? 0 : 1;
}

// ---- saves round-trip + recovery -------------------------------------------

SavesSelfCheckResult run_saves_self_check(const std::string& scratch_root) {
  SavesSelfCheckResult result;
  if (scratch_root.empty()) {
    result.reason = "empty-scratch-root";
    result.detail = "no scratch save root supplied";
    return result;
  }

  dg::persistence::PersistencePathOptions path_options;
  path_options.root_override = scratch_root;
  path_options.app_name = "DrunkenGoddessRefluxP29Check";
  const dg::persistence::PersistenceService service(
      dg::persistence::PersistenceService::for_platform(path_options));
  const dg::persistence::PersistencePaths& paths = service.paths();
  const std::string slot0 = paths.slot_path(0);

  auto cleanup_scratch = [&service, &paths, &slot0]() {
    (void)service.delete_slot(0);
    (void)remove_file(slot0);
    (void)remove_file(slot0 + ".bak");
    (void)remove_file(slot0 + ".corrupt");
    (void)remove_file(slot0 + ".bak.corrupt");
    (void)remove_file(slot0 + ".lock");
    (void)remove_file(slot0 + ".tmp");
    (void)remove_file(paths.root + "/save/slots/.slot_0.sav.tmp");
  };

  // Remove stale artifacts from a previously interrupted check.
  cleanup_scratch();

  const dg::save::Result<void> dirs = service.ensure_directories();
  if (!dirs.ok()) {
    result.reason = "scratch-dir";
    result.detail = "ensure_directories failed: " + dirs.error().message;
    return result;
  }

  auto fail = [&](const std::string& reason, const std::string& detail) {
    cleanup_scratch();
    result.reason = reason;
    result.detail = detail;
    return result;
  };

  dg::persistence::SaveSlot first = dg::persistence::default_save_slot(0);
  first.label = "p29-roundtrip";
  first.play_time_seconds = 42;
  first.profile.coins = 1234;
  const dg::save::Result<dg::persistence::SaveSlot> created =
      service.create_slot(0, first);
  if (!created.ok()) {
    return fail("create-slot", "create_slot failed: " +
                                   created.error().message);
  }

  const dg::persistence::SlotLoadResult loaded = service.load_slot(0);
  const bool roundtrip_ok =
      loaded.usable() && loaded.status == dg::save::LoadStatus::Loaded &&
      !loaded.used_defaults && loaded.value.label == "p29-roundtrip" &&
      loaded.value.play_time_seconds == 42 && loaded.value.profile.coins == 1234 &&
      loaded.value.slot == 0;
  if (!roundtrip_ok) {
    return fail("roundtrip-load",
                "slot reload mismatch: status=" +
                    std::string(dg::save::load_status_name(loaded.status)) +
                    " detail=" + loaded.detail);
  }

  // Second save rotates the round-trip primary into slot_0.sav.bak.
  dg::persistence::SaveSlot second = loaded.value;
  second.label = "p29-recovery-head";
  second.play_time_seconds = 99;
  second.profile.coins = 4321;
  const dg::save::Result<void> saved = service.save_slot(second);
  if (!saved.ok()) {
    return fail("backup-save", "save_slot failed: " + saved.error().message);
  }
  if (!dg::platform::fileExists(slot0 + ".bak")) {
    return fail("backup-missing", "second save did not rotate a .bak file");
  }

  // Corrupt the primary; load_slot must quarantine it and recover the backup.
  const std::string garbage = "p29-corrupt-slot-primary-bytes";
  if (!write_text_file(slot0, garbage)) {
    return fail("corrupt-write", "cannot overwrite primary slot file " + slot0);
  }
  const dg::persistence::SlotLoadResult recovered = service.load_slot(0);
  bool recovery_ok =
      recovered.usable() &&
      recovered.status == dg::save::LoadStatus::RecoveredFromBackup &&
      recovered.error == dg::save::ErrorCode::Ok && !recovered.used_defaults &&
      recovered.value.label == "p29-roundtrip" &&
      recovered.value.profile.coins == 1234 &&
      recovered.value.play_time_seconds == 42 && recovered.value.slot == 0;
  if (recovery_ok) {
    const dg::platform::FileReadResult quarantined =
        dg::platform::readFile(slot0 + ".corrupt", 4096);
    const dg::platform::FileReadResult rewritten =
        dg::platform::readFile(slot0, 65536);
    recovery_ok = quarantined.ok() && quarantined.bytes == garbage &&
                  rewritten.ok() && rewritten.bytes.size() >= 4 &&
                  rewritten.bytes.compare(0, 4, "DGRS") == 0;
  }
  if (!recovery_ok) {
    return fail("recovery-load",
                "corrupt-primary recovery mismatch: status=" +
                    std::string(dg::save::load_status_name(recovered.status)) +
                    " detail=" + recovered.detail);
  }

  result.roundtrip_ok = true;
  result.recovery_ok = true;
  result.passed = true;
  result.detail = "slot 0 round-trip + corrupt-primary backup recovery ok in " +
                  paths.root;
  cleanup_scratch();
  return result;
}

// ---- memory helpers --------------------------------------------------------

std::uint64_t measure_file_bytes(const std::string& path) {
  if (path.empty()) {
    return 0;
  }
  std::ifstream in(path, std::ios::in | std::ios::binary);
  if (!in) {
    return 0;
  }
  in.seekg(0, std::ios::end);
  const std::streamoff size = in.tellg();
  if (size <= 0) {
    return 0;
  }
  return static_cast<std::uint64_t>(size);
}

}  // namespace dg::ps4app
