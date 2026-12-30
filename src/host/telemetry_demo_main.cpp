// dg_telemetry_demo - deterministic host demo/report for the s07 runtime
// telemetry module.
//
// The telemetry log stream is written to stdout in the canonical line format
// (the same bytes that would be echoed to stderr / GoldHEN Klog on device).
// A two/three-line human summary is printed to stderr. --out appends the log
// records to a crash-safe telemetry file; --fatal simulates a fatal crash after
// the scripted session to exercise the fatal handler flush path (process exits
// non-zero via abort).
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <string>
#include <utility>

#include "core/log.h"
#include "core/telemetry.h"
#include "platform/fatal.h"

using namespace dg::core;

namespace {

// 2026-12-29T12:00:00Z; fixed base for deterministic demo timestamps.
constexpr std::int64_t kDemoBaseEpochSeconds = 1798545600;
constexpr std::uint64_t kMiB = 1024ULL * 1024ULL;

void print_usage() {
  std::printf(
      "usage: dg_telemetry_demo [options]\n"
      "  --out PATH   append telemetry records to PATH (default: stream only)\n"
      "  --fatal      simulate a fatal crash after the scripted session\n"
      "  --help       show this help\n"
      "\n"
      "Emits deterministic startup milestones, frame timing stats and memory\n"
      "counters on stdout using the s07 telemetry line format (fixed clock:\n"
      "2026-12-29T12:00:00Z + scripted monotonic offsets).\n");
}

}  // namespace

int main(int argc, char** argv) {
  std::string out_path;
  bool simulate_fatal = false;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i] != nullptr ? argv[i] : "";
    if (arg == "--help" || arg == "-h") {
      print_usage();
      return 0;
    }
    if (arg == "--fatal") {
      simulate_fatal = true;
      continue;
    }
    if (arg == "--out") {
      if (i + 1 >= argc || argv[i + 1] == nullptr) {
        std::fprintf(stderr, "error: missing value for --out\n");
        return 2;
      }
      out_path = argv[++i];
      continue;
    }
    if (arg.rfind("--out=", 0) == 0) {
      out_path = arg.substr(6);
      if (out_path.empty()) {
        std::fprintf(stderr, "error: missing value for --out\n");
        return 2;
      }
      continue;
    }
    std::fprintf(stderr, "error: unknown option %s\n", arg.c_str());
    print_usage();
    return 2;
  }

  std::uint64_t clock_ns = 0;
  auto advance_ms = [&clock_ns](std::uint64_t ms) {
    clock_ns += ms * 1000000ULL;
  };

  TelemetryConfig config;
  config.ring_capacity = 8;  // small on purpose: the summary shows rollover
  config.clock.monotonic_nanos = [&clock_ns]() { return clock_ns; };
  config.clock.wall_time = [&clock_ns]() {
    return std::chrono::system_clock::time_point{
        std::chrono::duration_cast<std::chrono::system_clock::duration>(
            std::chrono::seconds{kDemoBaseEpochSeconds} +
            std::chrono::nanoseconds{clock_ns})};
  };
  if (!out_path.empty()) {
    config.log_file_path = out_path;
  }

  Telemetry telemetry(std::move(config));
  if (!out_path.empty() && !telemetry.log_file_open()) {
    std::fprintf(stderr, "error: cannot open telemetry log file: %s\n",
                 telemetry.last_file_error().c_str());
    return 1;
  }

  std::string fatal_error;
  if (!telemetry.install_fatal_handler(&fatal_error)) {
    std::fprintf(stderr, "error: %s\n", fatal_error.c_str());
    return 1;
  }
  telemetry.set_echo_sink(make_stream_sink(std::cout));

  // Scripted startup session (durations match the [ASSUMED] budgets in
  // docs/ps4/runtime_constraints.md section 6.4).
  telemetry.milestone(StartupMilestone::ProcessStart);

  advance_ms(42);
  telemetry.set_memory_usage(MemoryCategory::Executable, 48 * kMiB);
  telemetry.add_memory_usage(MemoryCategory::Runtime,
                             static_cast<std::int64_t>(6 * kMiB));
  telemetry.milestone(StartupMilestone::PlatformReady);

  advance_ms(61);
  telemetry.set_memory_usage(MemoryCategory::FileCache, 2 * kMiB);
  telemetry.milestone(StartupMilestone::PackageReady);

  advance_ms(512);
  telemetry.set_memory_usage(MemoryCategory::RenderTargets, 24 * kMiB);
  telemetry.set_memory_usage(MemoryCategory::Textures, 64 * kMiB);
  telemetry.set_memory_usage(MemoryCategory::Gameplay, 32 * kMiB);
  telemetry.set_memory_usage(MemoryCategory::Audio, 8 * kMiB);
  telemetry.milestone(StartupMilestone::TitleReady);

  advance_ms(280);
  for (int i = 0; i < 120; ++i) {
    std::uint64_t duration_nanos = 16666667ULL;  // 60 FPS budget
    if (i == 47) {
      duration_nanos = 22000000ULL;  // one slow frame (> budget)
    } else if (i % 20 == 0) {
      duration_nanos = 16000000ULL;
    }
    telemetry.record_frame(duration_nanos);
  }
  telemetry.log_frame_stats();
  // Drop texture usage after title load; peak stays at 64 MiB.
  telemetry.set_memory_usage(MemoryCategory::Textures, 48 * kMiB);
  telemetry.milestone(StartupMilestone::InteractiveReady);

  advance_ms(60);
  telemetry.milestone(StartupMilestone::StartupComplete);
  telemetry.log_memory_snapshot();

  if (simulate_fatal) {
    dg::platform::fatalError("simulated fatal: demo crash path");
  }

  telemetry.flush();
  telemetry.uninstall_fatal_handler();
  std::fprintf(stderr, "%s\n", telemetry.summary().c_str());
  return 0;
}
