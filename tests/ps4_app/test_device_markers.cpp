// Deterministic host tests for the p29 device marker contract helpers
// (src/ps4_app/device_markers.h): canonical marker formatters, reason
// sanitisation, the real persistence save round-trip/recovery helper and the
// console-commands check helper. No PS4 SDK headers are included.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <string>

#include "ps4_app/device_markers.h"
#include "platform/file.h"
#include "platform/paths.h"

namespace {

int g_failures = 0;

#define CHECK(condition)                                                     \
  do {                                                                       \
    if (!(condition)) {                                                      \
      ++g_failures;                                                          \
      std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);       \
    }                                                                        \
  } while (false)

#define CHECK_EQ(actual, expected)                                           \
  do {                                                                       \
    const auto& actual_value = (actual);                                     \
    const auto& expected_value = (expected);                                 \
    if (!(actual_value == expected_value)) {                                 \
      ++g_failures;                                                          \
      std::printf("FAIL %s:%d: %s != %s\n", __FILE__, __LINE__, #actual,     \
                  #expected);                                                \
    }                                                                        \
  } while (false)

using namespace dg::ps4app;

bool contains(const std::string& text, const std::string& needle) {
  return text.find(needle) != std::string::npos;
}

std::string unique_temp_dir(const char* tag) {
  static int counter = 0;
  const auto stamp =
      std::chrono::steady_clock::now().time_since_epoch().count();
  return dg::platform::pathJoin(
      dg::platform::tempDirectory(),
      std::string("dg_p29_") + tag + "_" + std::to_string(stamp) + "_" +
          std::to_string(counter++));
}

void test_sanitize_reason() {
  CHECK_EQ(sanitize_marker_reason(""), std::string("unknown"));
  CHECK_EQ(sanitize_marker_reason("   "), std::string("unknown"));
  CHECK_EQ(sanitize_marker_reason("no-pad"), std::string("no-pad"));
  CHECK_EQ(sanitize_marker_reason("open failed: device/error"),
           std::string("open-failed-device-error"));
  CHECK_EQ(sanitize_marker_reason("-leading-"), std::string("leading"));
  const std::string long_reason = std::string(200, 'x');
  CHECK(sanitize_marker_reason(long_reason).size() <= 96u);
  const std::string hostile = "a b\nc\td";
  const std::string safe = sanitize_marker_reason(hostile);
  CHECK(safe.find(' ') == std::string::npos);
  CHECK(safe.find('\n') == std::string::npos);
  CHECK(safe.find('\t') == std::string::npos);
}

void test_audio_marker() {
  AudioMarkerObservation pass;
  pass.open = true;
  pass.running = true;
  pass.sample_rate = 48000;
  pass.channels = 2;
  pass.device_errors = 0;
  pass.blocks_submitted = 3;
  pass.frames_submitted = 192;
  CHECK(audio_marker_passed(pass));
  const std::string pass_payload = format_audio_marker(pass);
  CHECK_EQ(pass_payload,
           std::string("open=true running=true sampleRate=48000 channels=2 "
                       "deviceErrors=0 blocks=3 frames=192"));
  CHECK(pass_payload.find("failed") == std::string::npos);
  CHECK_EQ(std::string(kAudioMarkerCategory) + ": " + pass_payload,
           std::string("audio: open=true running=true sampleRate=48000 "
                       "channels=2 deviceErrors=0 blocks=3 frames=192"));

  AudioMarkerObservation not_open = pass;
  not_open.open = false;
  CHECK(!audio_marker_passed(not_open));
  const std::string not_open_payload = format_audio_marker(not_open);
  CHECK(contains(not_open_payload, "RESULT FAIL reason=not-open"));
  CHECK(contains(not_open_payload, "open=false"));

  AudioMarkerObservation not_running = pass;
  not_running.running = false;
  CHECK(!audio_marker_passed(not_running));
  CHECK(contains(format_audio_marker(not_running),
                 "RESULT FAIL reason=not-running"));

  AudioMarkerObservation wrong_rate = pass;
  wrong_rate.sample_rate = 44100;
  CHECK(!audio_marker_passed(wrong_rate));
  CHECK(contains(format_audio_marker(wrong_rate),
                 "RESULT FAIL reason=spec-mismatch"));

  AudioMarkerObservation wrong_channels = pass;
  wrong_channels.channels = 1;
  CHECK(!audio_marker_passed(wrong_channels));

  AudioMarkerObservation errors = pass;
  errors.device_errors = 2;
  CHECK(!audio_marker_passed(errors));
  const std::string errors_payload = format_audio_marker(errors);
  CHECK(contains(errors_payload, "RESULT FAIL"));
  CHECK(contains(errors_payload, "deviceErrors=2"));

  AudioMarkerObservation explicit_reason = pass;
  explicit_reason.fail_reason = "open failed";
  CHECK(!audio_marker_passed(explicit_reason));
  CHECK(contains(format_audio_marker(explicit_reason),
                 "RESULT FAIL reason=open-failed"));
}

void test_pad_marker() {
  PadMarkerObservation pass;
  pass.ready = true;
  pass.connected = true;
  pass.polls = 3;
  pass.fresh_frames = 3;
  CHECK(pad_marker_passed(pass));
  CHECK_EQ(format_pad_marker(pass),
           std::string("RESULT PASS mapping=automated physical_mapping=manual "
                       "polls=3 fresh_frames=3"));
  CHECK(format_pad_marker(pass).find("failed") == std::string::npos);

  PadMarkerObservation no_polls = pass;
  no_polls.polls = 0;
  no_polls.fresh_frames = 0;
  CHECK(!pad_marker_passed(no_polls));
  const std::string no_polls_payload = format_pad_marker(no_polls);
  CHECK(contains(no_polls_payload, "RESULT FAIL reason=no-fresh-frames"));
  CHECK(contains(no_polls_payload, "polls=0"));

  PadMarkerObservation disconnected = pass;
  disconnected.connected = false;
  CHECK(!pad_marker_passed(disconnected));
  CHECK(contains(format_pad_marker(disconnected),
                 "RESULT FAIL reason=pad-not-connected"));

  PadMarkerObservation not_started = pass;
  not_started.ready = false;
  CHECK(!pad_marker_passed(not_started));
  CHECK(contains(format_pad_marker(not_started),
                 "RESULT FAIL reason=not-started"));

  PadMarkerObservation explicit_reason = pass;
  explicit_reason.fail_reason = "input unavailable";
  CHECK(!pad_marker_passed(explicit_reason));
  CHECK(contains(format_pad_marker(explicit_reason),
                 "RESULT FAIL reason=input-unavailable"));
}

void test_video_marker() {
  VideoMarkerObservation pass;
  pass.playing = true;
  pass.width = 1280;
  pass.height = 720;
  pass.uploads = 4;
  pass.uploaded_frames = 4;
  pass.upload_failures = 0;
  CHECK(video_marker_passed(pass));
  CHECK_EQ(format_video_marker(pass),
           std::string("RESULT PASS width=1280 height=720 uploads=4 "
                       "uploaded_frames=4 upload_failures=0"));
  // The evaluator fail pattern is "video:.*failed"; a passing line must not
  // contain that substring.
  CHECK(format_video_marker(pass).find("failed") == std::string::npos);

  VideoMarkerObservation no_frames = pass;
  no_frames.uploaded_frames = 0;
  CHECK(!video_marker_passed(no_frames));
  CHECK(contains(format_video_marker(no_frames),
                 "RESULT FAIL reason=no-frames-uploaded"));

  VideoMarkerObservation failures = pass;
  failures.upload_failures = 1;
  CHECK(!video_marker_passed(failures));
  const std::string failures_payload = format_video_marker(failures);
  CHECK(contains(failures_payload, "RESULT FAIL reason=upload-failures"));
  CHECK(failures_payload.find("failed") == std::string::npos);

  VideoMarkerObservation stopped = pass;
  stopped.playing = false;
  CHECK(!video_marker_passed(stopped));
  CHECK(contains(format_video_marker(stopped),
                 "RESULT FAIL reason=not-playing"));

  VideoMarkerObservation explicit_reason = pass;
  explicit_reason.fail_reason = "preload failed";
  CHECK(!video_marker_passed(explicit_reason));
  CHECK(contains(format_video_marker(explicit_reason),
                 "RESULT FAIL reason=preload-failed"));
}

void test_saves_and_cleanup_markers() {
  SavesMarkerObservation saves_pass;
  saves_pass.roundtrip_ok = true;
  saves_pass.recovery_ok = true;
  CHECK(saves_marker_passed(saves_pass));
  CHECK_EQ(format_saves_marker(saves_pass),
           std::string("RESULT PASS roundtrip=ok recovery=ok"));
  CHECK_EQ(format_saves_line(saves_pass),
           std::string("saves: RESULT PASS roundtrip=ok recovery=ok"));

  SavesMarkerObservation saves_fail;
  saves_fail.roundtrip_ok = true;
  saves_fail.recovery_ok = false;
  CHECK(!saves_marker_passed(saves_fail));
  const std::string saves_fail_payload = format_saves_marker(saves_fail);
  CHECK(contains(saves_fail_payload, "RESULT FAIL reason=recovery-check-failed"));
  CHECK(contains(saves_fail_payload, "roundtrip=ok recovery=fail"));
  const std::string saves_fail_line = format_saves_line(saves_fail);
  CHECK_EQ(saves_fail_line,
           std::string("saves: RESULT FAIL reason=recovery-check-failed "
                       "roundtrip=ok recovery=fail"));
  CHECK(contains(saves_fail_line, "saves: RESULT FAIL reason="));

  CleanupMarkerObservation cleanup_pass;
  cleanup_pass.audio_closed = true;
  cleanup_pass.pad_closed = true;
  cleanup_pass.video_closed = true;
  cleanup_pass.renderer_closed = true;
  CHECK(cleanup_marker_passed(cleanup_pass));
  CHECK_EQ(format_cleanup_marker(cleanup_pass),
           std::string("RESULT PASS audio_closed=1 pad_closed=1 video_closed=1 "
                       "renderer_closed=1"));
  CHECK(format_cleanup_marker(cleanup_pass).find("failed") == std::string::npos);

  CleanupMarkerObservation cleanup_fail = cleanup_pass;
  cleanup_fail.video_closed = false;
  CHECK(!cleanup_marker_passed(cleanup_fail));
  const std::string cleanup_fail_payload = format_cleanup_marker(cleanup_fail);
  CHECK(contains(cleanup_fail_payload,
                 "RESULT FAIL reason=teardown-incomplete"));
  CHECK(contains(cleanup_fail_payload, "video_closed=0"));
}

void test_console_commands_format() {
  CHECK_EQ(format_console_commands_payload(true),
           std::string("RESULT PASS --version --help --self-test "
                       "--telemetry-file --no-telemetry --log-file"));
  CHECK_EQ(format_console_commands_line(true),
           std::string("console_commands: RESULT PASS --version --help "
                       "--self-test --telemetry-file --no-telemetry "
                       "--log-file"));
  CHECK_EQ(format_console_commands_payload(false, "no log file"),
           std::string("RESULT FAIL reason=no-log-file"));
  CHECK_EQ(format_console_commands_line(false, ""),
           std::string("console_commands: RESULT FAIL reason=check-failed"));
  CHECK(format_console_commands_line(true).find("failed") == std::string::npos);
}

void test_console_commands_checks() {
  const std::string scratch = unique_temp_dir("console");
  const ConsoleCommandsCheckResult result = run_console_commands_checks(scratch);
  CHECK(result.passed);
  CHECK(result.version_ok);
  CHECK(result.help_ok);
  CHECK(result.self_test_ok);
  CHECK(result.telemetry_file_ok);
  CHECK(result.no_telemetry_ok);
  CHECK(result.log_file_ok);
  CHECK(result.reason.empty());
  CHECK(!dg::platform::fileExists(
      dg::platform::pathJoin(scratch, "telemetry_probe.log")));
  CHECK(!dg::platform::fileExists(
      dg::platform::pathJoin(scratch, "no_telemetry_probe.log")));
  CHECK(!dg::platform::fileExists(
      dg::platform::pathJoin(scratch, "log_file_probe.log")));

  const std::string log_path =
      dg::platform::pathJoin(scratch, "console_commands.log");
  const int code = run_console_commands_check_cli(log_path);
  CHECK_EQ(code, 0);
  const dg::platform::FileReadResult file =
      dg::platform::readFile(log_path, 65536);
  CHECK(file.ok());
  CHECK(contains(file.bytes,
                 "console_commands: RESULT PASS --version --help --self-test "
                 "--telemetry-file --no-telemetry --log-file"));
  std::remove(log_path.c_str());
}

void test_saves_self_check() {
  const std::string root = unique_temp_dir("saves");
  const SavesSelfCheckResult result = run_saves_self_check(root);
  CHECK(result.passed);
  CHECK(result.roundtrip_ok);
  CHECK(result.recovery_ok);
  CHECK(result.reason.empty());
  CHECK(result.detail.find("round-trip") != std::string::npos);
  // Scratch slot artifacts are removed after the check.
  const std::string slot_path =
      dg::platform::pathJoin(root, "save/slots/slot_0.sav");
  CHECK(!dg::platform::fileExists(slot_path));
  CHECK(!dg::platform::fileExists(slot_path + ".bak"));
  CHECK(!dg::platform::fileExists(slot_path + ".corrupt"));
  CHECK(!dg::platform::fileExists(slot_path + ".lock"));

  const SavesSelfCheckResult empty = run_saves_self_check("");
  CHECK(!empty.passed);
  CHECK_EQ(empty.reason, std::string("empty-scratch-root"));
}

void test_measure_file_bytes() {
  const std::string dir = unique_temp_dir("measure");
  std::string error;
  CHECK(dg::platform::createDirectories(dir, &error));
  const std::string path = dg::platform::pathJoin(dir, "probe.bin");
  {
    std::ofstream out(path, std::ios::out | std::ios::binary | std::ios::trunc);
    const std::string payload(321, 'a');
    out.write(payload.data(), static_cast<std::streamsize>(payload.size()));
  }
  CHECK_EQ(measure_file_bytes(path), static_cast<std::uint64_t>(321));
  CHECK_EQ(measure_file_bytes(dg::platform::pathJoin(dir, "missing.bin")),
           static_cast<std::uint64_t>(0));
  CHECK_EQ(measure_file_bytes(""), static_cast<std::uint64_t>(0));
  std::remove(path.c_str());
}

}  // namespace

int main() {
  test_sanitize_reason();
  test_audio_marker();
  test_pad_marker();
  test_video_marker();
  test_saves_and_cleanup_markers();
  test_console_commands_format();
  test_console_commands_checks();
  test_saves_self_check();
  test_measure_file_bytes();

  if (g_failures != 0) {
    std::printf("dg_device_markers_tests: %d failure(s)\n", g_failures);
    return 1;
  }
  std::printf("dg_device_markers_tests: all checks passed\n");
  return 0;
}
