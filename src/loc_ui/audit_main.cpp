// loc_ui_audit: deterministic r22 localization + font atlas integration audit.
//
// Usage:
//   loc_ui_audit [--repo DIR] [--out FILE] [--check] [--atlas-pages DIR]
//
//   --repo DIR         repository root (default: current directory)
//   --out FILE         write the generated JSON report to FILE (relative paths
//                      are resolved against the current directory)
//   --check            compare FILE (or analysis/text/loc_ui_integration_report.json
//                      under --repo) byte-for-byte with a freshly generated
//                      report and require every internal check to pass
//   --atlas-pages DIR  optional directory to probe font_atlas_NNN.r8 pages
//
// Exit codes: 0 success, 1 generation/check failure, 2 usage error.
#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <string_view>

#include "loc_ui/loc_ui_report.h"

namespace {

const char* kDefaultReportPath = "analysis/text/loc_ui_integration_report.json";

void print_usage(std::ostream& out) {
  out << "usage: loc_ui_audit [--repo DIR] [--out FILE] [--check] "
         "[--atlas-pages DIR]\n";
}

bool read_all(const std::string& path, std::string* out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (!in.good() && !in.eof()) {
    return false;
  }
  *out = buffer.str();
  return true;
}

bool write_all(const std::string& path, std::string_view data) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    return false;
  }
  out.write(data.data(), static_cast<std::streamsize>(data.size()));
  return out.good();
}

std::string join_path(const std::string& base, const std::string& rel) {
  if (base.empty()) {
    return rel;
  }
  if (base.back() == '/' || base.back() == '\\') {
    return base + rel;
  }
  return base + "/" + rel;
}

}  // namespace

int main(int argc, char** argv) {
  std::string repo = ".";
  std::string out_path;
  bool has_out = false;
  bool check = false;
  std::string atlas_pages_dir;

  for (int i = 1; i < argc; ++i) {
    const std::string_view arg = argv[i];
    if (arg == "--help" || arg == "-h") {
      print_usage(std::cout);
      return 0;
    }
    if (arg == "--check") {
      check = true;
      continue;
    }
    if (arg == "--repo" || arg == "--out" || arg == "--atlas-pages") {
      if (i + 1 >= argc) {
        std::cerr << "loc_ui_audit: missing value for " << arg << "\n";
        print_usage(std::cerr);
        return 2;
      }
      const std::string value = argv[++i];
      if (arg == "--repo") {
        repo = value;
      } else if (arg == "--out") {
        out_path = value;
        has_out = true;
      } else {
        atlas_pages_dir = value;
      }
      continue;
    }
    std::cerr << "loc_ui_audit: unknown option " << arg << "\n";
    print_usage(std::cerr);
    return 2;
  }

  dg::loc_ui::IntegrationReportOptions options;
  options.repo_root = repo;
  options.atlas_pages_dir = atlas_pages_dir;
  const dg::loc_ui::IntegrationReportResult result =
      dg::loc_ui::build_integration_report(options);
  if (result.json.empty()) {
    std::cerr << "loc_ui_audit: error: "
              << (result.error.empty() ? "report generation failed" : result.error)
              << "\n";
    return 1;
  }

  if (check) {
    const std::string target =
        has_out ? out_path : join_path(repo, kDefaultReportPath);
    std::string existing;
    if (!read_all(target, &existing)) {
      std::cerr << "loc_ui_audit: cannot read report for --check: " << target
                << "\n";
      return 1;
    }
    if (existing != result.json) {
      std::cerr << "loc_ui_audit: report mismatch: " << target
                << " differs from freshly generated output (file="
                << existing.size() << " bytes, generated=" << result.json.size()
                << " bytes)\n";
      return 1;
    }
    if (!result.ok) {
      std::cerr << "loc_ui_audit: report checks failed: " << result.error
                << "\n";
      return 1;
    }
    std::cout << "loc_ui_audit: check ok: " << target << " ("
              << result.json.size() << " bytes)\n";
    return 0;
  }

  if (has_out) {
    if (!write_all(out_path, result.json)) {
      std::cerr << "loc_ui_audit: cannot write report: " << out_path << "\n";
      return 1;
    }
    if (!result.ok) {
      std::cerr << "loc_ui_audit: report checks failed: " << result.error
                << "\n";
    }
    std::cout << "loc_ui_audit: wrote " << out_path << " ("
              << result.json.size() << " bytes, all_ok="
              << (result.ok ? "true" : "false") << ")\n";
    return result.ok ? 0 : 1;
  }

  std::fwrite(result.json.data(), 1, result.json.size(), stdout);
  if (!result.ok) {
    std::cerr << "loc_ui_audit: report checks failed: " << result.error
              << "\n";
    return 1;
  }
  return 0;
}
