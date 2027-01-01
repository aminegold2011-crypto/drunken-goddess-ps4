// Deterministic integration audit report for the r22 loc_ui runtime.
//
// Consumes the committed datasets:
//   data/localization/{index.json,localization.json}
//   data/ui/{font_manifest.json,font_cmap_ranges.json}
//   analysis/fonts/{font_atlas_manifest.json,font_atlas_coverage.json}
// and produces `analysis/text/loc_ui_integration_report.json` (LF JSON).
#pragma once

#include <string>

namespace dg::loc_ui {

struct IntegrationReportOptions {
  // Repository root used to resolve the relative dataset paths.
  std::string repo_root = ".";
  // Optional directory containing font_atlas_NNN.r8 pages (default: not probed).
  std::string atlas_pages_dir;
};

struct IntegrationReportResult {
  bool ok = false;       // report built AND all internal checks passed
  bool all_checks = false;
  std::string json;      // deterministic LF JSON document (ends with "\n")
  std::string error;     // load/validation error or first failing check
};

// Loads the datasets through LocUiRuntime, runs every audit and returns the
// deterministic JSON report text. Never touches the filesystem for output.
IntegrationReportResult build_integration_report(
    const IntegrationReportOptions& options = {});

}  // namespace dg::loc_ui
