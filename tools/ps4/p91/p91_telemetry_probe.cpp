// p91 helper telemetry capture probe (host only).
//
// Drives the real RuntimeStateTelemetry observer + dg::core::AppTelemetry file
// log through the nine canonical flow states and emits STATE / STATE_SUMMARY
// records to a real telemetry.log. Used by verify_p91_entry.py telemetry to
// validate the actual observer log grammar end to end without PS4 hardware.
//
// Build (from a configured host build tree that has dg_core + dg_ps4_app):
//   see tools/ps4/p91/verify_candidate.ps1
//
// Usage: p91_telemetry_probe <telemetry.log>
#include <cstdint>
#include <cstdio>
#include <string>

#include "core/app_telemetry.h"
#include "core/telemetry.h"
#include "ps4_app/runtime_state_telemetry.h"

namespace {

struct Step {
  dg::ps4app::RuntimeFlowState state;
  const char* trigger;
  const char* detail;
  std::uint64_t frame;
  std::uint64_t advance_ms;
};

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::fprintf(stderr, "usage: %s <telemetry.log>\n", argv[0]);
    return 2;
  }
  dg::core::AppTelemetryOptions options;
  options.enabled = true;
  options.log_file_path = argv[1];
  options.echo_to_stderr = false;
  options.install_fatal_handler = false;
  options.attach_logger = false;
  dg::core::AppTelemetry telemetry;
  std::string error;
  if (!telemetry.initialize(options, nullptr, &error) ||
      telemetry.telemetry() == nullptr) {
    std::fprintf(stderr, "AppTelemetry initialize failed: %s\n",
                 error.c_str());
    return 1;
  }
  if (!telemetry.log_file_open()) {
    std::fprintf(stderr, "AppTelemetry log file not open: %s (%s)\n",
                 argv[1], telemetry.last_file_error().c_str());
    telemetry.shutdown();
    return 1;
  }

  std::uint64_t mono = 1000000000ULL;
  dg::ps4app::RuntimeStateTelemetry observer(
      telemetry.telemetry(), [&mono]() { return mono; });
  const Step steps[] = {
      {dg::ps4app::RuntimeFlowState::Boot, "boot.start", "host_probe", 0, 0},
      {dg::ps4app::RuntimeFlowState::Title, "boot.complete", "title", 4, 60},
      {dg::ps4app::RuntimeFlowState::Menu, "title.new_game", "menu", 8, 60},
      {dg::ps4app::RuntimeFlowState::Bar, "menu.start", "bar", 12, 60},
      {dg::ps4app::RuntimeFlowState::Search, "bar.win", "search", 20, 120},
      {dg::ps4app::RuntimeFlowState::Result, "search.complete", "result", 30, 90},
      {dg::ps4app::RuntimeFlowState::Pause, "gameplay.pause", "pause", 40, 90},
      {dg::ps4app::RuntimeFlowState::Settings, "pause.settings", "settings", 44, 30},
      {dg::ps4app::RuntimeFlowState::SaveLoad, "settings.save", "slot0", 50, 40},
  };
  for (const Step& step : steps) {
    mono += step.advance_ms * 1000000ULL;
    if (!observer.enter(step.state, step.trigger, step.detail, step.frame)) {
      std::fprintf(stderr, "observer.enter failed for %s\n",
                   dg::ps4app::runtimeFlowStateName(step.state));
      telemetry.shutdown();
      return 1;
    }
  }
  mono += 20ULL * 1000000ULL;
  if (!observer.finish(52) || !observer.fullFlowCovered()) {
    std::fprintf(stderr, "observer.finish failed (coverage=%llu/9)\n",
                 static_cast<unsigned long long>(observer.coverage()));
    telemetry.shutdown();
    return 1;
  }
  telemetry.flush();
  telemetry.shutdown();
  std::printf("p91_telemetry_probe: states=9 coverage=%llu/9 log=%s\n",
              static_cast<unsigned long long>(observer.coverage()), argv[1]);
  return 0;
}
