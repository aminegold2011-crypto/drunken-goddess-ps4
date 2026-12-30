// Deterministic host tests for the r09 A/V sync module.
//
// Usage: dg_avsync_tests [--timing-report <path>]
//   --timing-report writes the deterministic r01 scenario timing report.
#include <fstream>
#include <iostream>
#include <string>

#include "test_harness.h"

int main(int argc, char** argv) {
  std::string timingReportPath;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--timing-report") {
      if (i + 1 >= argc) {
        std::cerr << "--timing-report requires a path\n";
        return 2;
      }
      timingReportPath = argv[++i];
    } else if (arg.rfind("--timing-report=", 0) == 0) {
      timingReportPath = arg.substr(std::string("--timing-report=").size());
    } else {
      std::cerr << "unknown argument: " << arg << "\n";
      return 2;
    }
  }

  using namespace dg::avsync::test;
  runClockTests();
  runSchedulerTests();
  runTimelineTests();
  runIntegrationTests();
  runR01ScenarioTests();

  if (!timingReportPath.empty()) {
    std::ofstream out(timingReportPath, std::ios::binary | std::ios::trunc);
    if (!out) {
      std::cerr << "failed to open timing report path: " << timingReportPath
                << "\n";
      return 2;
    }
    out << g_timingReport;
    if (!out) {
      std::cerr << "failed to write timing report: " << timingReportPath
                << "\n";
      return 2;
    }
  }

  std::cout << "dg_avsync_tests: " << g_checks << " checks, " << g_failures
            << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
