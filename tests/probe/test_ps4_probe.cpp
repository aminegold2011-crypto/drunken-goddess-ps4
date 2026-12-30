// Host unit tests for the standalone PS4 device probe core (task s15).
//
// Verifies mode resolution, offline self-test checks, host device-mode
// refusal, marker safety (offline output never triggers device_run.py's
// canonical patterns) and JSON/text determinism. No PS4 hardware required.
#include <iostream>
#include <string>
#include <vector>

#include "probe/ps4_probe_core.hpp"

namespace {

int g_checks = 0;
int g_failures = 0;

void expect(bool condition, const std::string& name) {
  ++g_checks;
  if (condition) {
    std::cout << "PASS " << name << "\n";
  } else {
    ++g_failures;
    std::cout << "FAIL " << name << "\n";
  }
}

bool contains(const std::string& haystack, const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

std::string join(const std::vector<std::string>& lines) {
  std::string out;
  for (const std::string& line : lines) {
    out += line;
    out += '\n';
  }
  return out;
}

// Canonical device_run.py triggers that offline output must never contain.
bool hasDeviceTrigger(const std::string& text) {
  static const char* kForbidden[] = {
      "open=",     "running=",   "sampleRate=", "deviceErrors=",
      "audio:",    "video:",     "pad:",        "cleanup:",
      "saves:",    "console_commands:", "pad: RESULT", "video: RESULT"};
  for (const char* needle : kForbidden) {
    if (contains(text, needle)) {
      std::cout << "  forbidden marker present: " << needle << "\n";
      return true;
    }
  }
  return false;
}

}  // namespace

int main() {
  using namespace dg::probe;

  // ---- sanitizeReason
  expect(sanitizeReason("") == "unknown", "sanitize.empty_is_unknown");
  expect(sanitizeReason("bad: reason=1\nopen=true") ==
             "bad_ reason_1_open_true",
         "sanitize.replaces_marker_characters");
  expect(sanitizeReason("ok/path-1.2_x") == "ok/path-1.2_x",
         "sanitize.keeps_allowed_ascii");
  expect(sanitizeReason("a\tb:c=d") == "a_b_c_d",
         "sanitize.replaces_control_and_separators");

  // ---- mode resolution on host
  expect(probeModeName(ProbeMode::Offline) == std::string("offline"),
         "mode.name_offline");
  expect(probeModeName(ProbeMode::Device) == std::string("device"),
         "mode.name_device");
  expect(probeModeName(ProbeMode::Auto) == std::string("auto"),
         "mode.name_auto");
  expect(!deviceModeSupported(), "mode.host_has_no_device_backends");
  expect(resolveProbeMode(ProbeMode::Auto) == ProbeMode::Offline,
         "mode.auto_resolves_offline_on_host");
  expect(resolveProbeMode(ProbeMode::Offline) == ProbeMode::Offline,
         "mode.offline_stays_offline");
  expect(resolveProbeMode(ProbeMode::Device) == ProbeMode::Device,
         "mode.device_stays_requested");

  // ---- offline full probe (auto -> offline on host)
  ProbeOptions offline;
  ProbeResult result = runProbe(offline);
  expect(result.mode == "offline", "offline.mode_is_offline");
  expect(result.requestedMode == ProbeMode::Auto, "offline.requested_auto");
  expect(!result.deviceBackends, "offline.device_backends_false");
  expect(result.passed, "offline.passed");
  expect(result.schema == "dgps4.probe.v1", "offline.schema");
  expect(!result.platform.empty(), "offline.platform_nonempty");
  expect(result.checks.size() == 4u, "offline.four_checks");
  if (result.checks.size() == 4u) {
    expect(result.checks[0].name == "audio" && result.checks[0].passed &&
               !result.checks[0].skipped,
           "offline.audio_check_passed");
    expect(result.checks[1].name == "pad" && result.checks[1].passed &&
               !result.checks[1].skipped,
           "offline.pad_check_passed");
    expect(result.checks[2].name == "video" && result.checks[2].passed &&
               !result.checks[2].skipped,
           "offline.video_check_passed");
    expect(result.checks[3].name == "cleanup" && result.checks[3].passed &&
               !result.checks[3].skipped,
           "offline.cleanup_check_passed");
  }
  const std::vector<std::string> textLines = renderTextLines(result);
  expect(textLines == result.lines, "offline.render_uses_result_lines");
  const std::string text = join(textLines);
  expect(!textLines.empty() && textLines.back() == "probe: RESULT PASS",
         "offline.last_line_result_pass");
  expect(contains(text, "probe: offline audio PASS"),
         "offline.audio_line_safe_prefix");
  expect(contains(text, "probe: offline pad PASS"),
         "offline.pad_line_safe_prefix");
  expect(contains(text, "probe: offline video PASS"),
         "offline.video_line_safe_prefix");
  expect(contains(text, "probe: offline cleanup PASS"),
         "offline.cleanup_line_safe_prefix");
  expect(!hasDeviceTrigger(text), "offline.text_has_no_device_triggers");

  // ---- JSON report
  const std::string json = renderJson(result);
  expect(renderJson(result) == json, "offline.json_deterministic");
  expect(contains(json, "\"schema\": \"dgps4.probe.v1\""),
         "offline.json_schema");
  expect(contains(json, "\"mode\": \"offline\""), "offline.json_mode");
  expect(contains(json, "\"passed\": true"), "offline.json_passed");
  expect(contains(json, "\"skip_video\": false"), "offline.json_skip_video");
  expect(!hasDeviceTrigger(json), "offline.json_has_no_device_triggers");

  // ---- second run is deterministic
  ProbeResult result2 = runProbe(offline);
  expect(renderTextLines(result2) == textLines, "offline.text_deterministic");
  expect(renderJson(result2) == json, "offline.json_second_run_identical");

  // ---- --skip-video
  ProbeOptions skip;
  skip.mode = ProbeMode::Offline;
  skip.skipVideo = true;
  ProbeResult skipped = runProbe(skip);
  expect(skipped.passed, "skip_video.overall_passed");
  expect(skipped.skipVideo, "skip_video.flag_recorded");
  expect(skipped.checks.size() == 4u, "skip_video.four_checks");
  if (skipped.checks.size() == 4u) {
    expect(skipped.checks[2].name == "video" && skipped.checks[2].skipped &&
               !skipped.checks[2].passed,
           "skip_video.video_marked_skipped");
    expect(skipped.checks[0].passed && skipped.checks[1].passed &&
               skipped.checks[3].passed,
           "skip_video.other_checks_passed");
  }
  const std::string skipText = join(renderTextLines(skipped));
  expect(contains(skipText, "probe: offline video SKIPPED"),
         "skip_video.video_skipped_line");
  expect(!contains(skipText, "probe: offline video PASS"),
         "skip_video.no_video_pass_claim");
  expect(!hasDeviceTrigger(skipText), "skip_video.text_has_no_device_triggers");
  expect(!hasDeviceTrigger(renderJson(skipped)),
         "skip_video.json_has_no_device_triggers");

  // ---- host --mode device is refused honestly (no fake evidence)
  ProbeOptions device;
  device.mode = ProbeMode::Device;
  ProbeResult refused = runProbe(device);
  expect(!refused.passed, "device_host.fails");
  expect(refused.mode == "device", "device_host.mode_device");
  expect(refused.error == "device-backends-unavailable",
         "device_host.error_reason");
  expect(refused.checks.empty(), "device_host.no_fake_checks");
  const std::string refusedText = join(renderTextLines(refused));
  expect(contains(refusedText, "probe: mode=device"),
         "device_host.mode_line");
  expect(contains(refusedText, "device_backends=0"),
         "device_host.no_device_backends");
  expect(contains(refusedText,
                  "probe: RESULT FAIL reason=device-backends-unavailable"),
         "device_host.fail_line");
  expect(!hasDeviceTrigger(refusedText),
         "device_host.text_has_no_device_triggers");
  expect(!contains(refusedText, "RESULT PASS"),
         "device_host.never_claims_pass");

  std::cout << "dg_ps4_probe_tests: " << g_checks << " checks, " << g_failures
            << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
