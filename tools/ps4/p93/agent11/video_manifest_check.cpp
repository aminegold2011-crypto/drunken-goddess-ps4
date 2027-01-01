// Standalone host CLI: run the real runtime PreparedMovieManifest validator
// (src/runtime/video_manifest.cpp) against a manifest file on disk.
//
// Usage: video_manifest_check <prepared_movies_manifest.json>
// Exit 0 only when parse + validatePreparedMovieManifest both succeed.
#include <cstdint>
#include <iostream>
#include <string>

#include "runtime/video_service.h"

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cerr << "usage: video_manifest_check <manifest.json>\n";
    return 2;
  }
  dg::runtime::PreparedManifest manifest;
  dg::runtime::ManifestValidationReport report;
  dg::runtime::PreparedManifestValidationOptions options;
  options.expectedVideoCount = 85;
  options.computePackDigest = true;
  options.requireAllVerified = true;
  std::string error;
  const bool ok = dg::runtime::loadPreparedMovieManifest(
      argv[1], &manifest, &report, options, &error);
  std::cout << "{\n"
            << "  \"ok\": " << (ok ? "true" : "false") << ",\n"
            << "  \"policy\": \"" << manifest.policy << "\",\n"
            << "  \"manifest_sha256\": \"" << report.manifestSha256 << "\",\n"
            << "  \"manifest_bytes\": " << report.manifestBytes << ",\n"
            << "  \"videos_checked\": " << report.videosChecked << ",\n"
            << "  \"copy_count\": " << report.copyCount << ",\n"
            << "  \"remux_faststart_count\": " << report.remuxFaststartCount << ",\n"
            << "  \"transcode_count\": " << report.transcodeCount << ",\n"
            << "  \"total_input_bytes\": " << report.totalInputBytes << ",\n"
            << "  \"total_output_bytes\": " << report.totalOutputBytes << ",\n"
            << "  \"computed_pack_digest\": \"" << report.computedPackDigest << "\",\n"
            << "  \"declared_pack_digest\": \"" << report.declaredPackDigest << "\",\n"
            << "  \"pack_digest_matched\": "
            << (report.packDigestMatched ? "true" : "false") << ",\n"
            << "  \"total_errors\": " << report.totalErrors << ",\n"
            << "  \"error\": \"" << error << "\",\n"
            << "  \"errors\": [";
  for (size_t i = 0; i < report.errors.size(); ++i) {
    if (i != 0) std::cout << ", ";
    std::cout << "\"" << report.errors[i] << "\"";
  }
  std::cout << "]\n}\n";
  if (!ok) {
    std::cerr << dg::runtime::formatManifestValidationReport(report) << "\n";
    return 1;
  }
  return 0;
}
