// r11 unified host runtime app shell - session + process entry points.
//
// run_runtime_session() executes one deterministic fixed-dt runtime session on
// the host (no OS window unless --windowed) and produces:
//   * a deterministic text trace (dg_runtime_trace_v1)
//   * a canonical golden key=value manifest (dg_runtime_golden_v1)
//   * optional final framebuffer capture (.ppm / .png)
//   * optional golden verification (exit code 3 on mismatch)
//
// run_runtime_app() is the process-level front end shared by app_main.cpp and
// the host tests: it parses the CLI contract, configures logging/telemetry and
// dispatches help/version/self-test/replay-golden/run actions with the exit
// codes documented in app_options.h (0 ok, 1 runtime error, 2 usage error,
// 3 golden mismatch, 4 replay golden verification failed, 5 self-test failed).
#pragma once

#include <cstdint>
#include <iosfwd>
#include <string>
#include <vector>

#include "core/selftest.h"
#include "runtime/app_options.h"

namespace dg::core {
class Telemetry;
}

namespace dg::app {

struct RuntimeRunResult {
  // ok == true when the session executed to completion without an
  // infrastructure error. Golden verification mismatches still have ok ==
  // true but exit_code == 3 and golden_mismatch == true.
  bool ok = false;
  int exit_code = 0;
  std::string error;

  // Simulation.
  std::uint64_t ticks_requested = 0;
  std::uint64_t ticks_run = 0;
  std::string final_state = "-";
  std::string final_stack = "-";
  bool quit_requested = false;

  // Localization + BootFlow integration.
  bool localization_loaded = false;
  std::string initial_ui_language;
  std::string initial_boot_language;
  std::string boot_active_language;
  std::string boot_phase = "None";
  bool boot_title_reached = false;
  bool boot_flow_persisted = false;
  std::uint64_t boot_save_writes = 0;
  std::uint64_t boot_trace_entries = 0;
  std::string boot_trace_hash = "-";
  std::string boot_error_code = "None";
  std::string boot_error_detail;

  // AssetRegistry seam.
  bool assets_mounted = false;
  bool strict_assets = false;
  std::string assets_trace;
  bool asset_probe_ok = false;
  std::uint64_t asset_probe_size = 0;
  std::string asset_probe_sha256;

  // r21 VideoService manifest validation.
  bool video_manifest_checked = false;
  bool video_manifest_ok = false;
  std::uint64_t video_manifest_videos = 0;
  std::string video_manifest_sha256;

  // r28 PersistenceService seam.
  bool persistence_disk = false;
  std::uint64_t save_store_loads = 0;
  std::uint64_t save_store_saves = 0;
  std::string last_save_detail;

  // App states / shared counters.
  std::uint64_t score = 0;
  std::uint64_t confirms = 0;
  std::uint64_t cancels = 0;
  std::uint64_t gameplay_ticks = 0;
  std::uint64_t pause_opens = 0;
  std::uint64_t settings_opens = 0;
  std::uint64_t title_actions = 0;
  std::string last_title_action = "none";
  bool entered_gameplay = false;
  bool opened_pause = false;
  bool opened_settings = false;
  std::string last_ui_event = "-";

  // d06 offline audio seam.
  std::uint64_t audio_blocks = 0;
  std::uint64_t audio_nonzero_blocks = 0;
  std::uint64_t audio_frames = 0;
  std::uint64_t audio_one_shots = 0;
  double audio_peak = 0.0;
  std::uint64_t audio_voices_started = 0;
  std::uint64_t audio_voices_finished = 0;

  // d04 renderer / window presenter seam.
  std::string backend = "software";
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint64_t render_frames = 0;
  std::uint64_t render_draw_calls = 0;
  std::uint64_t render_triangles = 0;
  std::uint64_t scene_frames = 0;
  std::string framebuffer_sha256 = "-";
  std::uint32_t framebuffer_width = 0;
  std::uint32_t framebuffer_height = 0;
  bool framebuffer_saved = false;
  bool windowed_requested = false;
  bool windowed_active = false;
  std::uint64_t window_events = 0;
  std::uint64_t window_resizes = 0;

  // Artifacts.
  std::string trace_text;
  std::string trace_sha256;
  std::string golden_text;
  bool trace_written = false;
  bool golden_written = false;
  bool golden_verified = false;
  bool golden_mismatch = false;
  std::string golden_mismatch_detail;
};

// Runs one deterministic session with the supplied parsed options. No global
// logger/telemetry setup is performed here; the process entry does that.
// When options.perf_enabled is set and a telemetry sink is supplied, the
// session emits PERF_* records (p81); telemetry and trace output are never
// mixed, so deterministic traces/goldens are unchanged by --perf.
RuntimeRunResult run_runtime_session(const AppOptions& options,
                                     dg::core::Telemetry* telemetry = nullptr);

// Returns an empty string when the two golden manifests are canonically equal
// (LF-normalized header + key=value lines); otherwise a single-line human
// readable difference summary ("key 'score' expected=... actual=...").
std::string compare_golden_manifests(const std::string& expected,
                                     const std::string& actual);

// App-level smoke checks used by `dg_runtime --self-test` (does not run the
// full runtime session; core smoke checks are added by run_self_tests()).
dg::core::SelfTestResult run_runtime_app_self_tests(
    const dg::core::SelfTestReporter& reporter = {});

// Process-level entry. `out`/`err` receive user-facing CLI output.
int run_runtime_app(int argc, const char* const* argv, std::ostream& out,
                    std::ostream& err);
int run_runtime_app(const std::vector<std::string>& args, std::ostream& out,
                    std::ostream& err);

}  // namespace dg::app
