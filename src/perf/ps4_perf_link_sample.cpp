// PS4 build-path link sample for the p81 performance harness
// (dg_perf_ps4_sample).
//
// This executable is compiled and linked only for the PS4/OpenOrbis target
// (DG_TARGET_PS4). It proves that the p81 perf module (dg_perf) builds and
// links as a real PS4 ELF with the same dg::core::Telemetry surface the host
// harness uses. It performs no synthetic timing measurements: it emits the
// session header and a zero-frame budget record so the record grammar can be
// checked on-console once PS4 hardware is available.
//
// Console run (when hardware is available):
//   dg_perf_ps4_sample [--telemetry-file /app0/perf_ps4_sample.log]
// Output: PERF_* records on stdout (and in the optional telemetry log).
// Real console baseline numbers are PENDING hardware; see
// docs/ps4/performance_baselines.md.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <string_view>

#include "core/telemetry.h"
#include "dg/perf/perf_harness.hpp"

namespace {

void print_usage() {
  std::printf(
      "usage: dg_perf_ps4_sample [--telemetry-file PATH]\n"
      "  Emits PERF_SESSION and PERF_BUDGET records for the base_ps4_8gb\n"
      "  profile without running a workload (PS4 build-path link sample).\n");
}

void print_ring(const dg::core::Telemetry& telemetry) {
  for (const dg::core::TelemetryEntry& entry : telemetry.ring_snapshot()) {
    std::printf("%s\n", entry.line.c_str());
  }
}

}  // namespace

int main(int argc, char** argv) {
  std::string telemetry_file;
  for (int i = 1; i < argc; ++i) {
    const std::string_view arg(argv[i]);
    if (arg == "--help" || arg == "-h") {
      print_usage();
      return 0;
    }
    if (arg == "--telemetry-file" && i + 1 < argc) {
      telemetry_file = argv[++i];
      continue;
    }
    std::fprintf(stderr, "error: unknown or incomplete argument: %s\n",
                 std::string(arg).c_str());
    print_usage();
    return 2;
  }

  dg::core::TelemetryConfig config;
  config.ring_capacity = 512;
  if (!telemetry_file.empty()) {
    config.log_file_path = telemetry_file;
    config.create_log_directory = true;
  }
  std::unique_ptr<dg::core::Telemetry> telemetry;
  telemetry = std::make_unique<dg::core::Telemetry>(config);

  dg::perf::PerfHarnessConfig harness_config;
  harness_config.workload = "ps4-link-sample";
  harness_config.target = "ps4-build-path";
  harness_config.backend =
#if defined(__ORBIS__) || defined(DG_TARGET_PS4)
      "ps4-elf-link-only";
#else
      "host";
#endif
  harness_config.width = 1280;
  harness_config.height = 720;
  // No workload is executed here; zero-frame summary only.
  harness_config.emit_frames = false;

  dg::perf::PerfHarness harness(*telemetry, harness_config);
  harness.emit_begin();
  harness.emit_summary();
  telemetry->flush();

  print_ring(*telemetry);
  return 0;
}
