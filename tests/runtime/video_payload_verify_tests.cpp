// fix05 agent-1: manifest-vs-payload verification tests.
//
// Deterministic host tests (synthetic DGFV fixtures + malformed files +
// VideoService fail-closed preload) plus env-gated real-media verification:
//   DG_VIDEO_VERIFY_TEST_MANIFEST / DG_VIDEO_VERIFY_TEST_MOVIES
//   DG_VIDEO_VERIFY_TEST_ACTION_MANIFEST (real MP4 preload through OpenH264)
//
// The executable also acts as a manifest verifier CLI:
//   dg_video_payload_verify_tests --manifest <json> --movies-root <dir>
//       [--expect-failures N] [--no-require-iso-bmff] [--no-sha256]
//       [--verbose]
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

#include "runtime/video_payload_verify.h"
#include "test_harness.h"

namespace dg::runtime::test {
namespace {

std::string hexOf(const std::string& bytes) {
  return sha256Hex(bytes.data(), bytes.size());
}

PreparedMovieInfo makeDgfvMovie(uint64_t bytes, const std::string& sha) {
  PreparedMovieInfo movie;
  movie.index = 0;
  movie.filename = "T_TEST_VERIFY.mp4";
  movie.output.width = 8;
  movie.output.height = 8;
  movie.output.nbFrames = 12;
  movie.output.fpsRational = "10/1";
  movie.output.fpsNumerator = 10;
  movie.output.fpsDenominator = 1;
  movie.output.fps = 10.0;
  movie.output.durationSeconds = 1.2;
  movie.output.bytes = bytes;
  movie.output.sha256 = sha;
  movie.output.hasAudio = false;
  return movie;
}

void testH264Helpers() {
  std::cout << "[test] h264ProfileLevelHelpers\n";
  CHECK(std::string(h264ProfileName(100)) == "High");
  CHECK(std::string(h264ProfileName(77)) == "Main");
  CHECK(std::string(h264ProfileName(66)) == "Baseline");
  CHECK(std::string(h264ProfileName(1)) == "unknown");

  uint8_t profile = 0;
  uint8_t level = 0;
  // SPS NAL unit including the 0x67 NAL header byte.
  const std::vector<uint8_t> sps = {0x67, 100, 0x00, 40, 0x11};
  CHECK(parseH264SpsProfileLevel(sps, &profile, &level));
  CHECK(profile == 100);
  CHECK(level == 40);
  // Raw SPS payload without the NAL header byte.
  const std::vector<uint8_t> raw = {77, 0x00, 31};
  CHECK(parseH264SpsProfileLevel(raw, &profile, &level));
  CHECK(profile == 77);
  CHECK(level == 31);
  CHECK(!parseH264SpsProfileLevel({0x67, 100}, &profile, &level));
  CHECK(!parseH264SpsProfileLevel({}, &profile, &level));
  CHECK(!parseH264SpsProfileLevel(sps, nullptr, &level));
}

void testDgfvPayloadVerification() {
  std::cout << "[test] dgfvNonIsoPayload\n";
  TempDir dir("verify_dgfv");
  const std::string path = dir.file("movie_00.mp4");
  CHECK(writeSyntheticDgfv(path, 8, 8, 10, 1, 12));
  const std::string bytes = readFile(path);
  CHECK(!bytes.empty());
  const uint64_t size = bytes.size();
  const std::string sha = hexOf(bytes);

  const PreparedMovieInfo matching = makeDgfvMovie(size, sha);
  PayloadVerifyResult result =
      verifyPreparedMoviePayload(matching, path);
  CHECK(result.ok);
  CHECK(!result.inspected);
  CHECK(!result.videoChecked);
  CHECK(!result.audioChecked);
  CHECK(result.bytesChecked);
  CHECK(result.sha256Checked);
  CHECK(result.isDgfv);
  CHECK(!result.isIsoBmff);
  CHECK(result.actualBytes == size);
  CHECK(result.actualSha256 == sha);
  CHECK(result.mismatches.empty());
  CHECK(result.error.empty());
  CHECK(containsText(result.describe(), "DGFV"));
  CHECK(containsText(result.formatReport(), "ok=true"));

  // requireIsoBmff=true rejects synthetic DGFV payloads.
  PayloadVerifyOptions requireIso;
  requireIso.requireIsoBmff = true;
  result = verifyPreparedMoviePayload(matching, path, requireIso);
  CHECK(!result.ok);
  CHECK(!result.inspected);
  CHECK(containsText(result.error, "DGFV"));
  CHECK(containsText(result.error, "requireIsoBmff"));
  CHECK(result.mismatches.empty());

  // Byte size mismatch.
  PreparedMovieInfo badBytes = matching;
  badBytes.output.bytes = size + 1;
  result = verifyPreparedMoviePayload(badBytes, path);
  CHECK(!result.ok);
  CHECK(result.mismatches.size() == 1);
  CHECK(containsText(result.mismatches[0], "bytes: manifest="));
  CHECK(containsText(result.describe(), "manifest/payload mismatch"));

  // SHA-256 mismatch.
  PreparedMovieInfo badSha = matching;
  badSha.output.sha256 = std::string(64, '0');
  result = verifyPreparedMoviePayload(badSha, path);
  CHECK(!result.ok);
  CHECK(result.mismatches.size() == 1);
  CHECK(containsText(result.mismatches[0], "sha256: manifest="));
  CHECK(result.bytesChecked);
  CHECK(result.sha256Checked);

  // SHA-256 check can be disabled.
  PayloadVerifyOptions noSha;
  noSha.verifySha256 = false;
  result = verifyPreparedMoviePayload(badSha, path, noSha);
  CHECK(result.ok);
  CHECK(!result.sha256Checked);

  // Both byte fields unset: only non-MP4 detection applies.
  PreparedMovieInfo unset = matching;
  unset.output.bytes = 0;
  unset.output.sha256.clear();
  result = verifyPreparedMoviePayload(unset, path);
  CHECK(result.ok);
  CHECK(!result.bytesChecked);
  CHECK(!result.sha256Checked);

  // Missing file fails closed.
  result = verifyPreparedMoviePayload(matching, dir.file("missing.mp4"));
  CHECK(!result.ok);
  CHECK(!result.inspected);
  CHECK(containsText(result.error, "missing or not a regular file"));
}

void testMalformedIsoBmff() {
  std::cout << "[test] malformedIsoBmff\n";
  TempDir dir("verify_bad_mp4");

  // Plausible box header ("ftyp", size 12) with no payload/moov: must fail
  // ISO-BMFF parsing, never be accepted as a valid movie.
  const char rawBad[] = "\x00\x00\x00\x0c" "ftyp" "isom";
  const std::string bad(rawBad, sizeof(rawBad) - 1);
  const std::string badPath = dir.file("bad.mp4");
  writeFile(badPath, bad);
  PreparedMovieInfo movie = makeDgfvMovie(bad.size(), hexOf(bad));
  PayloadVerifyResult result = verifyPreparedMoviePayload(movie, badPath);
  CHECK(!result.ok);
  CHECK(!result.inspected);
  CHECK(result.isIsoBmff);
  CHECK(result.bytesChecked);
  CHECK(result.sha256Checked);
  CHECK(result.mismatches.empty());
  CHECK(containsText(result.error, "ISO-BMFF parse failed"));

  // Arbitrary non-MP4, non-DGFV bytes are rejected.
  const std::string text = "not an mp4 file at all";
  const std::string textPath = dir.file("text.mp4");
  writeFile(textPath, text);
  PreparedMovieInfo other = makeDgfvMovie(text.size(), hexOf(text));
  result = verifyPreparedMoviePayload(other, textPath);
  CHECK(!result.ok);
  CHECK(!result.inspected);
  CHECK(!result.isDgfv);
  CHECK(!result.isIsoBmff);
  CHECK(containsText(result.error, "not an ISO-BMFF MP4 movie"));
}

void testVideoServiceFailClosed() {
  std::cout << "[test] videoServiceFailClosedPreload\n";
  TempDir dir("verify_service");
  const std::string app0 = (dir.path() / "app0").string();
  const std::string payload =
      (dir.path() / "app0" / "movies" / "movie_00.mp4").string();
  CHECK(writeSyntheticDgfv(payload, 8, 8, 10, 1, 12));
  const std::string original = readFile(payload);
  const uint64_t size = original.size();
  const std::string sha = hexOf(original);

  CompactMovieSpec spec;
  spec.filename = "T_EVENT_VERIFY.mp4";
  spec.category = "Event";
  spec.action = "copy";
  spec.hasAudio = false;
  spec.width = 8;
  spec.height = 8;
  spec.fpsNum = 10;
  spec.fpsDen = 1;
  spec.nbFrames = 12;
  spec.shaInput = sha;
  spec.shaOutput = sha;
  spec.inputBytes = size;
  spec.outputBytes = size;

  MovieCatalog catalog;
  std::string catalogError;
  CHECK_MSG(buildCompactCatalog({spec}, &catalog, &catalogError),
            catalogError);
  CHECK(catalog.size() == 1);

  VideoPathConfig paths;
  paths.app0Root = app0;
  paths.app0Mount = "/app0";

  {
    // Verified preload succeeds for matching DGFV payloads (non-MP4 accepted
    // after byte/hash checks when requireIsoBmff is false).
    VideoServiceConfig cfg;
    cfg.paths = paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    MemoryFrameUploader uploader;
    cfg.uploader = &uploader;
    cfg.verifyPayload = true;
    cfg.verifyPayloadRequireIsoBmff = false;
    VideoService service(cfg);
    service.setCatalog(catalog);
    std::string error;
    CHECK_MSG(service.preload("T_EVENT_VERIFY.mp4", &error), error);
    CHECK(service.state() == VideoServiceState::Ready);
    CHECK(service.videoInfo().width == 8);
    CHECK(service.videoInfo().height == 8);
    CHECK(service.videoInfo().frameCount == 12);
    CHECK(service.lastMovie() != nullptr);
    CHECK(service.lastMovie()->index == 0);
    CHECK(service.stats().preloadFailures == 0);
    CHECK(uploader.uploadCount == 1);
  }

  {
    // Tampered payload (same manifest, different bytes/sha): preload fails
    // closed before the player opens anything, and the diagnostic names the
    // mismatching fields.
    CHECK(writeSyntheticDgfv(payload, 8, 8, 10, 1, 11));  // different content
    VideoServiceConfig cfg;
    cfg.paths = paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    MemoryFrameUploader uploader;
    cfg.uploader = &uploader;
    cfg.verifyPayload = true;
    VideoService service(cfg);
    service.setCatalog(catalog);
    std::string error;
    CHECK(!service.preload("T_EVENT_VERIFY.mp4", &error));
    CHECK(service.state() == VideoServiceState::Error);
    CHECK(containsText(error, "payload verification failed"));
    CHECK(containsText(error, "T_EVENT_VERIFY.mp4"));
    CHECK(containsText(error, "bytes: manifest="));
    CHECK(containsText(error, "sha256: manifest="));
    CHECK(containsText(service.lastError(), "payload verification failed"));
    CHECK(service.stats().preloadFailures == 1);
    CHECK(service.stats().playCalls == 0);
    CHECK(uploader.attempts == 0);
  }

  {
    // A wrong manifest record (fake synthetic fixture bytes/sha) is caught
    // when verification is enabled even for DGFV payloads.
    writeFile(payload, original);
    CompactMovieSpec fake = spec;
    fake.shaInput = sha256Hex("fake-output-sha");
    fake.shaOutput = fake.shaInput;
    fake.inputBytes = size + 100;
    fake.outputBytes = size + 100;
    MovieCatalog fakeCatalog;
    std::string fakeError;
    CHECK_MSG(buildCompactCatalog({fake}, &fakeCatalog, &fakeError), fakeError);
    VideoServiceConfig cfg;
    cfg.paths = paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    MemoryFrameUploader uploader;
    cfg.uploader = &uploader;
    cfg.verifyPayload = true;
    VideoService service(cfg);
    service.setCatalog(fakeCatalog);
    std::string error;
    CHECK(!service.preload("T_EVENT_VERIFY.mp4", &error));
    CHECK(service.state() == VideoServiceState::Error);
    CHECK(containsText(error, "payload verification failed"));
    CHECK(containsText(error, "bytes: manifest="));
    CHECK(containsText(error, "sha256: manifest="));
  }

  {
    // requireIsoBmff=true rejects a DGFV payload even when bytes/sha match.
    VideoServiceConfig cfg;
    cfg.paths = paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    MemoryFrameUploader uploader;
    cfg.uploader = &uploader;
    cfg.verifyPayload = true;
    cfg.verifyPayloadRequireIsoBmff = true;
    VideoService service(cfg);
    service.setCatalog(catalog);
    std::string error;
    CHECK(!service.preload("T_EVENT_VERIFY.mp4", &error));
    CHECK(service.state() == VideoServiceState::Error);
    CHECK(containsText(error, "payload verification failed"));
    CHECK(containsText(error, "DGFV"));
  }

  {
    // Default (verifyPayload=false) behaviour is unchanged: the same matching
    // payload still preloads without inspection.
    VideoServiceConfig cfg;
    cfg.paths = paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    MemoryFrameUploader uploader;
    cfg.uploader = &uploader;
    VideoService service(cfg);
    service.setCatalog(catalog);
    std::string error;
    CHECK_MSG(service.preload("T_EVENT_VERIFY.mp4", &error), error);
    CHECK(service.state() == VideoServiceState::Ready);
  }
}

void testManifestVerifierRealMedia() {
  const char* manifestEnv = std::getenv("DG_VIDEO_VERIFY_TEST_MANIFEST");
  const char* moviesEnv = std::getenv("DG_VIDEO_VERIFY_TEST_MOVIES");
  if (manifestEnv == nullptr || moviesEnv == nullptr ||
      *manifestEnv == '\0' || *moviesEnv == '\0') {
    return;
  }
  std::cout << "[test] manifestVerifierRealMedia\n";
  PreparedManifest manifest;
  ManifestValidationReport report;
  std::string loadError;
  PreparedManifestValidationOptions options;
  options.expectedVideoCount = 0;
  CHECK_MSG(loadPreparedMovieManifest(manifestEnv, &manifest, &report,
                                      options, &loadError),
            loadError);
  CHECK(report.totalErrors == 0);

  PayloadVerifyOptions verifyOptions;
  verifyOptions.requireIsoBmff = true;
  const ManifestPayloadVerifySummary summary =
      verifyPreparedManifestPayloads(manifest, moviesEnv, verifyOptions);
  std::cout << "manifest=" << manifestEnv << " movies_root=" << moviesEnv
            << " videos=" << summary.total << " passed=" << summary.passed
            << " failed=" << summary.failed
            << " inspected=" << summary.inspected << " non_iso_skipped="
            << summary.nonIsoSkipped << "\n";
  size_t expectedFailures = 0;
  if (const char* expectedEnv =
          std::getenv("DG_VIDEO_VERIFY_EXPECT_FAILURES")) {
    expectedFailures = static_cast<size_t>(std::strtoull(expectedEnv, nullptr, 10));
  }
  for (const auto& entry : summary.entries) {
    if (!entry.result.ok || !entry.resolveError.empty()) {
      std::cout << "FAIL index=" << entry.index
                << " filename=" << entry.filename << " path=" << entry.path
                << " detail="
                << (entry.resolveError.empty() ? entry.result.describe()
                                               : entry.resolveError)
                << "\n";
    }
  }
  CHECK(summary.total == manifest.videos.size());
  CHECK(summary.passed + summary.failed == summary.total);
  CHECK(summary.failed == expectedFailures);

  // Optional: real MP4 preload through VideoService + OpenH264 (uniform720
  // manifest succeeds; action manifest against the same uniform720 payloads
  // fails closed with the width mismatch).
  const char* actionManifestEnv =
      std::getenv("DG_VIDEO_VERIFY_TEST_ACTION_MANIFEST");
  if (actionManifestEnv != nullptr && *actionManifestEnv != '\0') {
    VideoServiceConfig cfg;
    cfg.paths.app0Root = moviesEnv;
    cfg.paths.app0Mount = "/app0";
    cfg.backend = VideoBackendKind::Ps4Decode;
    cfg.audioSync = AudioSyncMode::None;
    MemoryFrameUploader uploader;
    cfg.uploader = &uploader;
    cfg.verifyPayload = true;
    cfg.verifyPayloadRequireIsoBmff = true;
    VideoService service(cfg);
    std::string error;
    CHECK_MSG(service.loadManifest(manifestEnv, &report, &error), error);
    CHECK(service.catalog().size() == 85);
    CHECK_MSG(service.preload("T_EVENT_010_090.mp4", &error), error);
    CHECK(service.state() == VideoServiceState::Ready);
    CHECK(service.videoInfo().width == 1280);
    CHECK(service.videoInfo().height == 720);
    CHECK(service.videoInfo().frameCount == 26);
    CHECK(service.currentMovie() != nullptr);
    CHECK(service.currentMovie()->index == 0);
    std::cout << "service_verified_preload index=0 dims="
              << service.videoInfo().width << "x"
              << service.videoInfo().height
              << " frames=" << service.videoInfo().frameCount << "\n";

    VideoServiceConfig badCfg = cfg;
    MemoryFrameUploader badUploader;
    badCfg.uploader = &badUploader;
    VideoService badService(badCfg);
    std::string badError;
    CHECK_MSG(
        badService.loadManifest(actionManifestEnv, &report, &badError),
        badError);
    CHECK(!badService.preload("T_EVENT_010_090.mp4", &badError));
    CHECK(badService.state() == VideoServiceState::Error);
    CHECK(containsText(badError, "payload verification failed"));
    // Index 0 in the committed action manifest is the 1320x600 Main@L3.1
    // remux_faststart row, while the staged uniform720 payload is 1280x720
    // High@L4.0.
    CHECK(containsText(badError, "width: manifest=1320 payload=1280"));
    CHECK(containsText(badError, "height: manifest=600 payload=720"));
    CHECK(containsText(badError, "profile: manifest=Main payload=High"));
    CHECK(containsText(badError, "level: manifest=31 payload=40"));
    CHECK(containsText(badError, "sha256: manifest="));
    CHECK(badUploader.attempts == 0);
    std::cout << "service_action_manifest_fail_closed="
              << (badService.state() == VideoServiceState::Error ? "yes"
                                                                 : "no")
              << "\n";
  }
}

int runManifestCli(int argc, char** argv) {
  std::string manifestPath;
  std::string moviesRoot;
  size_t expectFailures = 0;
  bool requireIso = true;
  bool verifySha = true;
  bool verbose = false;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--manifest" && i + 1 < argc) {
      manifestPath = argv[++i];
    } else if (arg == "--movies-root" && i + 1 < argc) {
      moviesRoot = argv[++i];
    } else if (arg == "--expect-failures" && i + 1 < argc) {
      expectFailures = static_cast<size_t>(
          std::strtoull(argv[++i], nullptr, 10));
    } else if (arg == "--no-require-iso-bmff") {
      requireIso = false;
    } else if (arg == "--no-sha256") {
      verifySha = false;
    } else if (arg == "--verbose") {
      verbose = true;
    } else if (arg == "--help" || arg == "-h") {
      std::cout << "usage: dg_video_payload_verify_tests --manifest <json> "
                   "--movies-root <dir> [--expect-failures N] "
                   "[--no-require-iso-bmff] [--no-sha256] [--verbose]\n";
      return 0;
    } else {
      std::cerr << "unknown argument: " << arg << "\n";
      return 2;
    }
  }
  if (manifestPath.empty() || moviesRoot.empty()) {
    std::cerr << "--manifest and --movies-root are required\n";
    return 2;
  }
  PreparedManifest manifest;
  ManifestValidationReport report;
  PreparedManifestValidationOptions validationOptions;
  validationOptions.expectedVideoCount = 0;
  std::string error;
  if (!loadPreparedMovieManifest(manifestPath, &manifest, &report,
                                 validationOptions, &error)) {
    std::cerr << "manifest validation failed: " << error << "\n"
              << formatManifestValidationReport(report);
    return 1;
  }
  PayloadVerifyOptions options;
  options.requireIsoBmff = requireIso;
  options.verifySha256 = verifySha;
  const ManifestPayloadVerifySummary summary =
      verifyPreparedManifestPayloads(manifest, moviesRoot, options);
  std::cout << "manifest=" << manifestPath << "\n"
            << "movies_root=" << moviesRoot << "\n"
            << "manifest_bytes=" << report.manifestBytes << "\n"
            << "manifest_sha256=" << report.manifestSha256 << "\n"
            << "policy=" << manifest.policy << "\n"
            << "videos=" << summary.total << "\n"
            << "passed=" << summary.passed << "\n"
            << "failed=" << summary.failed << "\n"
            << "inspected=" << summary.inspected << "\n"
            << "non_iso_skipped=" << summary.nonIsoSkipped << "\n";
  for (const auto& entry : summary.entries) {
    const bool entryOk = entry.resolveError.empty() && entry.result.ok;
    if (!entryOk || verbose) {
      std::cout << (entryOk ? "PASS" : "FAIL") << " index=" << entry.index
                << " filename=" << entry.filename
                << " bytes=" << entry.result.actualBytes
                << " path=" << entry.path << " detail="
                << (entry.resolveError.empty() ? entry.result.describe()
                                               : entry.resolveError)
                << "\n";
    }
  }
  return summary.failed == expectFailures ? 0 : 1;
}

}  // namespace
}  // namespace dg::runtime::test

int main(int argc, char** argv) {
  using namespace dg::runtime::test;
  if (argc > 1) {
    return runManifestCli(argc, argv);
  }
  testH264Helpers();
  testDgfvPayloadVerification();
  testMalformedIsoBmff();
  testVideoServiceFailClosed();
  testManifestVerifierRealMedia();
  std::cout << "[video_payload_verify] checks=" << g_checks
            << " failures=" << g_failures << "\n";
  return g_failures == 0 ? 0 : 1;
}
