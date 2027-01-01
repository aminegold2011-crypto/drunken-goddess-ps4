// r21 runtime video service tests: entry point, SHA-256, prepared manifest
// validation, movie catalog lookup and prepared payload path resolution.
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "test_harness.h"

namespace dg::runtime::test {
namespace {

std::string toLowerCopy(std::string text) {
  for (char& c : text) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return text;
}

std::string replaceFirstOrDie(const std::string& text,
                              const std::string& from, const std::string& to,
                              const char* label) {
  const size_t pos = text.find(from);
  if (pos == std::string::npos) {
    std::cerr << "FATAL: mutation fixture '" << label
              << "' could not find pattern: " << from << "\n";
    ++g_failures;
    return text;
  }
  std::string out = text;
  out.replace(pos, from.size(), to);
  return out;
}

void testSha256() {
  CHECK(sha256Hex("") ==
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  CHECK(sha256Hex("abc") ==
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  CHECK(sha256Hex("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") ==
        "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  CHECK(sha256Hex("The quick brown fox jumps over the lazy dog") ==
        "d7a8fbb307d7809469ca9abcb0082e4f8d5651e46d3cdb762d02d0bf37c9e592");

  // Incremental updates must match a single-shot digest.
  const std::string chunk1 = "The quick brown ";
  const std::string chunk2 = "fox jumps over the lazy dog";
  Sha256 hash;
  hash.update(chunk1);
  hash.update(chunk2);
  CHECK(hash.finalHex() == sha256Hex(chunk1 + chunk2));

  // 1,000,000 'a' vector (FIPS 180-4).
  std::string million(1000000, 'a');
  CHECK(sha256Hex(million) ==
        "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");

  // Reusing an object after finalHex() requires reset().
  Sha256 reused;
  reused.update("abc");
  CHECK(reused.finalHex() ==
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  reused.reset();
  reused.update("abc");
  CHECK(reused.finalHex() ==
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
}

void testCommittedManifest() {
  const std::string path = DG_PREPARED_MANIFEST_PATH;
  const std::string json = readFile(path);
  CHECK_MSG(!json.empty(), "failed to read committed manifest: " + path);
  // Canonical uniform720 manifest: 2-space pretty JSON, CRLF line endings,
  // 85/85 transcodes, pinned byte-for-byte (see .gitattributes).
  CHECK(json.size() == 292017);
  CHECK(json.find("\r\n") != std::string::npos);
  CHECK(sha256Hex(json) ==
        "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f");

  PreparedManifest manifest;
  ManifestValidationReport report;
  std::string error;
  const bool ok = loadPreparedMovieManifest(path, &manifest, &report,
                                            PreparedManifestValidationOptions{},
                                            &error);
  if (!ok) {
    std::cerr << "committed manifest validation failed: " << error << "\n"
              << formatManifestValidationReport(report);
  }
  CHECK_MSG(ok, error);
  CHECK(report.ok);
  CHECK(report.totalErrors == 0);
  CHECK(report.errors.empty());
  CHECK(report.videosChecked == 85);
  CHECK(report.copyCount == 0);
  CHECK(report.remuxFaststartCount == 0);
  CHECK(report.transcodeCount == 85);
  CHECK(report.audioTrackCount == 84);
  CHECK(report.manifestBytes == 292017);
  CHECK(report.manifestSha256 ==
        "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f");
  CHECK(report.categoryCounts["Event"] == 14);
  CHECK(report.categoryCounts["Fam"] == 54);
  CHECK(report.categoryCounts["Logo"] == 3);
  CHECK(report.categoryCounts["Player"] == 14);
  CHECK(report.resolutionCounts.size() == 1);
  CHECK(report.resolutionCounts["1280x720"] == 85);
  CHECK(report.resolutionCounts.count("1320x600") == 0);
  CHECK(report.resolutionCounts.count("1920x1080") == 0);
  CHECK(report.actionCounts.size() == 1);
  CHECK(report.actionCounts.count("copy") == 0);
  CHECK(report.actionCounts.count("remux_faststart") == 0);
  CHECK(report.actionCounts["transcode"] == 85);
  CHECK(report.totalInputBytes == 484012981);
  CHECK(report.totalOutputBytes == 118386369);
  CHECK_NEAR(report.totalInputDurationSeconds, 354.18329, 1e-4);
  CHECK_NEAR(report.totalOutputDurationSeconds, 354.183332, 1e-4);
  CHECK(report.packDigestChecked);
  CHECK(report.packDigestMatched);
  CHECK(report.computedPackDigest ==
        "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa");
  CHECK(report.declaredPackDigest == report.computedPackDigest);
  CHECK(manifest.schema == "dgps4.prepared-movies.v1");
  CHECK(manifest.task == "e10");
  CHECK(manifest.policy == "uniform720");
  CHECK(manifest.videos.size() == 85);
  CHECK(manifest.output.payloadCommitted == false);
  CHECK(manifest.output.moviesSubdir == "movies");
  CHECK(manifest.output.namePattern == "movie_{index:02d}.mp4");
  CHECK(manifest.output.app0Prefix == "/app0/movies");
  CHECK(manifest.output.indexRange == "00..84");
  CHECK(manifest.summary.inputAudioTracks == 84);
  CHECK(manifest.summary.escalated == 0);

  // Spot-check representative entries: uniform720 policy transcodes every
  // movie, including inputs whose e04 action was copy/remux (entry 0 and 51).
  const PreparedMovieInfo& e0 = manifest.videos[0];
  CHECK(e0.index == 0);
  CHECK(e0.filename == "T_EVENT_010_090.mp4");
  CHECK(e0.category == "Event");
  CHECK(e0.logicalId == "/Game/Bacchus/Movie/Event/T_EVENT_010_090");
  CHECK(e0.e04Action == "copy");
  CHECK(e0.action == "transcode");
  CHECK(e0.input.fpsRational == "24/1");
  CHECK_NEAR(e0.input.fps, 24.0, 1e-9);
  CHECK(e0.input.nbFrames == 26);
  CHECK(e0.output.hasAudio);
  CHECK(!e0.output.hasCtts);
  CHECK(e0.output.profile == "High");
  CHECK(e0.output.level == 40);
  CHECK(e0.output.width == 1280);
  CHECK(e0.output.height == 720);
  CHECK(e0.verify.hasNoCttsField);
  CHECK(e0.verify.noCtts == 1);
  CHECK(e0.hasFfmpegArgs);
  CHECK(!e0.ffmpegArgs.empty());

  const PreparedMovieInfo& e1 = manifest.videos[1];
  CHECK(e1.filename == "T_EVENT_030_030.mp4");
  CHECK(e1.action == "transcode");
  CHECK(e1.hasFfmpegArgs);
  CHECK(!e1.ffmpegArgs.empty());
  CHECK(e1.output.profile == "High");
  CHECK(e1.output.level == 40);
  CHECK(e1.output.width == 1280);
  CHECK(e1.output.height == 720);
  CHECK(!e1.output.hasCtts);
  CHECK(e1.verify.noCtts == 1);

  const PreparedMovieInfo& e14 = manifest.videos[14];
  CHECK(e14.category == "Fam");
  CHECK(e14.logicalId ==
        "/Game/Bacchus/Movie/Fam/STANDBY_A_TYPEA_20261014/"
        "T_FAM_STANDBY_A_TYPEA_01/T_FAM_STANDBY_A_TYPEA_01");

  const PreparedMovieInfo& e51 = manifest.videos[51];
  CHECK(e51.index == 51);
  CHECK(e51.filename == "T_FAM_RULE_CUTIN.mp4");
  CHECK(e51.category == "Fam");
  CHECK(!e51.output.hasAudio);
  CHECK(!e51.input.hasAudio);
  CHECK(e51.output.audioCodec.empty());
  CHECK(e51.output.audioProfile.empty());
  CHECK(e51.output.audioSampleRate == 0);
  CHECK(e51.output.audioChannels == 0);
  CHECK(e51.output.audioBitRate == 0);
  CHECK(e51.verify.hasNoCttsField);
  CHECK(e51.verify.noCtts == 1);
  // Canonical uniform720: T_FAM_RULE_CUTIN.mp4 (e04 remux_faststart, no
  // audio) is transcoded to 1280x720 High@L4.0 with the section 5.1 recipe.
  CHECK(e51.e04Action == "remux_faststart");
  CHECK(e51.action == "transcode");
  CHECK(e51.hasFfmpegArgs);
  CHECK(!e51.ffmpegArgs.empty());
  CHECK(e51.output.width == 1280 && e51.output.height == 720);
  CHECK(e51.output.profile == "High" && e51.output.level == 40);
  CHECK(!e51.output.hasCtts);
  CHECK(!e51.input.faststart);
  CHECK(e51.output.faststart);

  for (const PreparedMovieInfo& m : manifest.videos) {
    CHECK(m.ok);
    CHECK(m.errors.empty());
    CHECK(m.verify.probe && m.verify.decode && m.verify.faststart &&
          m.verify.frames && m.verify.fps && m.verify.duration &&
          m.verify.audio);
    CHECK(m.output.width <= 1920 && m.output.height <= 1080);
    CHECK(m.output.level <= 42);
    CHECK(m.output.faststart);
    CHECK(m.input.hasAudio == m.output.hasAudio);
    CHECK(m.input.nbFrames == m.output.nbFrames);
    CHECK(m.input.fpsNumerator == m.output.fpsNumerator &&
          m.input.fpsDenominator == m.output.fpsDenominator);
    CHECK(m.output.sha256 != m.input.sha256 || m.action == "copy");
    CHECK(m.action == "copy" ? !m.hasFfmpegArgs : m.hasFfmpegArgs);
    CHECK(m.sourceRelpath.find("/Bacchus/Movie/" + m.category + "/") !=
          std::string::npos);
    CHECK(m.app0Path == "/app0/movies/movie_" +
                            std::string(m.index < 10 ? "0" : "") +
                            std::to_string(m.index) + ".mp4");
    CHECK(m.outputRelpath == "movies/movie_" +
                                 std::string(m.index < 10 ? "0" : "") +
                                 std::to_string(m.index) + ".mp4");
  }

  // The pack digest recomputation must agree with the declarative summary.
  std::string computed;
  std::string digestError;
  CHECK(computePreparedPackDigest(manifest, &computed, &digestError));
  CHECK(computed == manifest.summary.packDigestSha256);
  CHECK(computed ==
        "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa");

  const std::string reportText = formatManifestValidationReport(report);
  CHECK(containsText(reportText, "ok=true\n"));
  CHECK(containsText(reportText, "total_errors=0\n"));
  CHECK(containsText(reportText, "videos_checked=85\n"));
  CHECK(containsText(reportText, "actions: copy=0 remux_faststart=0 "
                                 "transcode=85\n"));
  CHECK(containsText(reportText, "categories=Event=14,Fam=54,Logo=3,"
                                 "Player=14\n"));
  CHECK(containsText(reportText, "audio_tracks=84\n"));
  CHECK(containsText(reportText, "pack_digest_matched=true\n"));
  CHECK(containsText(reportText, "manifest_sha256=" + report.manifestSha256 +
                                     "\n"));

  // Expected count stricter than the pack fails cleanly.
  PreparedManifest strictOut;
  ManifestValidationReport strictReport;
  std::string strictError;
  CHECK(!parsePreparedMovieManifest(
      json, "committed", &strictOut, &strictReport,
      [] {
        PreparedManifestValidationOptions o;
        o.expectedVideoCount = 86;
        return o;
      }(),
      &strictError));
  CHECK(!strictReport.ok);
  CHECK(strictReport.totalErrors >= 1);
  CHECK(containsText(strictError, "expected 86"));

  // Bad/missing file.
  ManifestValidationReport missingReport;
  PreparedManifest missingOut;
  std::string missingError;
  CHECK(!loadPreparedMovieManifest(path + ".does-not-exist", &missingOut,
                                   &missingReport,
                                   PreparedManifestValidationOptions{},
                                   &missingError));
  CHECK(!missingReport.ok);
  CHECK(missingReport.totalErrors == 1);
  CHECK(!missingReport.errors.empty());
  CHECK(containsText(missingReport.errors[0], "failed to open"));
  CHECK(containsText(missingError, "failed to open"));
}

void testManifestMutations() {
  const std::string base = readFile(DG_PREPARED_MANIFEST_PATH);
  CHECK(!base.empty());

  const auto expectFailure = [](const std::string& name,
                                const std::string& text,
                                const std::string& needle,
                                PreparedManifestValidationOptions options = {}) {
    PreparedManifest manifest;
    ManifestValidationReport report;
    std::string error;
    const bool ok = parsePreparedMovieManifest(text, name, &manifest, &report,
                                               options, &error);
    CHECK_MSG(!ok, name);
    CHECK_MSG(!report.ok, name);
    CHECK_MSG(report.totalErrors > 0, name);
    bool found = false;
    for (const std::string& e : report.errors) {
      if (containsText(e, needle)) {
        found = true;
        break;
      }
    }
    if (!found) {
      std::cerr << "  mutation '" << name << "': expected error containing '"
                << needle << "'; first errors:\n";
      for (size_t i = 0; i < report.errors.size() && i < 6; ++i) {
        std::cerr << "    " << report.errors[i] << "\n";
      }
    }
    CHECK_MSG(found, name + " -> " + needle);
    CHECK_MSG(!error.empty(), name);
  };

  // Canonical manifest is pretty-printed (2-space indent, CRLF) so the
  // committed-mutation fixtures match the formatted JSON tokens.
  expectFailure(
      "bad-schema",
      replaceFirstOrDie(base, "\"schema\": \"dgps4.prepared-movies.v1\"",
                        "\"schema\": \"dgps4.prepared-movies.v9\"",
                        "bad-schema"),
      "schema");
  expectFailure(
      "payload-committed",
      replaceFirstOrDie(base, "\"payload_committed\": false",
                        "\"payload_committed\": true", "payload-committed"),
      "payload_committed");
  expectFailure(
      "pack-digest-mismatch",
      replaceFirstOrDie(base, "\"pack_digest_sha256\": \"a670e088",
                        "\"pack_digest_sha256\": \"b670e088",
                        "pack-digest-mismatch"),
      "pack_digest_sha256 mismatch");
  expectFailure(
      "output-relpath-traversal",
      replaceFirstOrDie(base, "\"output_relpath\": \"movies/movie_00.mp4\"",
                        "\"output_relpath\": \"movies/../movie_00.mp4\"",
                        "output-relpath-traversal"),
      "output_relpath");
  // Note: the canonical uniform720 manifest has no copy entries, so the
  // copy-hash relation is exercised with a compact synthetic manifest below.
  expectFailure(
      "fps-zero-denominator",
      replaceFirstOrDie(base, "\"fps\": \"24/1\"", "\"fps\": \"24/0\"",
                        "fps-zero-denominator"),
      "fps");
  expectFailure(
      "unknown-action",
      replaceFirstOrDie(base, "\"action\": \"transcode\"",
                        "\"action\": \"teleport\"", "unknown-action"),
      "unsupported action");
  expectFailure(
      "missing-no-ctts",
      replaceFirstOrDie(base, "\"no_ctts\": true,", "", "missing-no-ctts"),
      "no_ctts");
  expectFailure(
      "faststart-box-order",
      replaceFirstOrDie(
          base,
          "\"top_level_boxes\": [\r\n          \"ftyp\",\r\n          "
          "\"moov\",\r\n          \"free\",\r\n          \"mdat\"\r\n        ]",
          "\"top_level_boxes\": [\r\n          \"ftyp\",\r\n          "
          "\"mdat\",\r\n          \"free\",\r\n          \"moov\"\r\n        ]",
          "faststart-box-order"),
      "moov' must appear before 'mdat'");

  // Digest check can be disabled explicitly.
  {
    const std::string text = replaceFirstOrDie(
        base, "\"pack_digest_sha256\": \"a670e088",
        "\"pack_digest_sha256\": \"b670e088", "digest-disabled");
    PreparedManifest manifest;
    ManifestValidationReport report;
    std::string error;
    PreparedManifestValidationOptions options;
    options.computePackDigest = false;
    CHECK_MSG(parsePreparedMovieManifest(text, "digest-disabled", &manifest,
                                         &report, options, &error),
              error);
    CHECK(report.ok);
    CHECK(!report.packDigestChecked);
    CHECK(!report.packDigestMatched);
  }

  // Strict JSON failures.
  {
    PreparedManifest manifest;
    ManifestValidationReport report;
    std::string error;
    CHECK(!parsePreparedMovieManifest("{\"schema\":", "bad-json", &manifest,
                                      &report,
                                      PreparedManifestValidationOptions{},
                                      &error));
    CHECK(!report.ok);
    CHECK(report.totalErrors == 1);
    CHECK(!report.errors.empty());
    CHECK(containsText(report.errors[0], "JSON parse error"));
    CHECK(manifest.videos.empty());
  }
  {
    PreparedManifest manifest;
    ManifestValidationReport report;
    std::string error;
    CHECK(!parsePreparedMovieManifest(
        "{\"schema\":\"a\",\"schema\":\"b\"}", "dup-key", &manifest, &report,
        PreparedManifestValidationOptions{}, &error));
    CHECK(report.totalErrors >= 1);
  }

  // Compact synthetic manifest mutations.
  {
    CompactMovieSpec copy;
    copy.filename = "T_EVENT_COMPACT_A.mp4";
    const std::string compact = buildCompactManifestJson({copy});

    // Sanity: the unmutated compact manifest is valid with count check off.
    {
      PreparedManifest manifest;
      ManifestValidationReport report;
      std::string error;
      PreparedManifestValidationOptions options;
      options.expectedVideoCount = 0;
      CHECK_MSG(parsePreparedMovieManifest(compact, "compact-ok", &manifest,
                                           &report, options, &error),
                error + "\n" + formatManifestValidationReport(report));
      CHECK(report.ok);
      CHECK(report.videosChecked == 1);
      CHECK(report.copyCount == 1);
    }

    // Copy action requires byte-identical input/output hashes.
    {
      CompactMovieSpec copyBad;
      copyBad.filename = "T_EVENT_COPY_SHA_BAD.mp4";
      copyBad.shaOutput = std::string(64, '0');
      expectFailure("compact-copy-sha-mismatch",
                    buildCompactManifestJson({copyBad}), "copy action",
                    [] {
                      PreparedManifestValidationOptions o;
                      o.expectedVideoCount = 0;
                      return o;
                    }());
    }

    expectFailure(
        "compact-actions-mismatch",
        replaceFirstOrDie(compact, "\"actions\":{\"copy\":1}",
                          "\"actions\":{\"copy\":2}",
                          "compact-actions-mismatch"),
        "summary.actions",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-input-bytes-mismatch",
        replaceFirstOrDie(compact, "\"input_bytes\":100000",
                          "\"input_bytes\":100001",
                          "compact-input-bytes-mismatch"),
        "summary.input_bytes",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-checks-mismatch",
        replaceFirstOrDie(compact, "\"checks\":{\"audio_ok\":1,",
                          "\"checks\":{\"audio_ok\":2,",
                          "compact-checks-mismatch"),
        "summary.checks",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-audio-tracks-mismatch",
        replaceFirstOrDie(compact, "\"input_audio_tracks\":1",
                          "\"input_audio_tracks\":0",
                          "compact-audio-tracks-mismatch"),
        "summary.input_audio_tracks",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-digest-recipe-empty",
        replaceFirstOrDie(
            compact,
            "\"pack_digest_recipe\":\"sha256 over index/action/sha/bytes lines\"",
            "\"pack_digest_recipe\":\"\"", "compact-digest-recipe-empty"),
        "pack_digest_recipe",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-audio-profile-missing",
        replaceFirstOrDie(compact, "\"audio_profile\":\"LC\",", "",
                          "compact-audio-profile-missing"),
        "audio_profile",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-has-audio-false-with-fields",
        replaceFirstOrDie(compact, "\"has_audio\":true",
                          "\"has_audio\":false",
                          "compact-has-audio-false-with-fields"),
        "has_audio",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-nb-frames-type",
        replaceFirstOrDie(compact, "\"nb_frames\":24", "\"nb_frames\":\"24\"",
                          "compact-nb-frames-type"),
        "nb_frames",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure(
        "compact-app0-mismatch",
        replaceFirstOrDie(compact, "\"app0_path\":\"/app0/movies/movie_00.mp4\"",
                          "\"app0_path\":\"/app0/other.mp4\"",
                          "compact-app0-mismatch"),
        "app0_path",
        [] {
          PreparedManifestValidationOptions o;
          o.expectedVideoCount = 0;
          return o;
        }());
    expectFailure("compact-expected-count-85", compact, "expected 85");

    // Remux faststart entry: non-faststart input, faststart output, B-frames
    // preserved (no_ctts null) is valid.
    {
      CompactMovieSpec remux;
      remux.filename = "T_FAM_REMUX_A.mp4";
      remux.category = "Fam";
      remux.action = "remux_faststart";
      remux.inputFaststart = false;
      remux.outputHasCtts = true;
      PreparedManifest manifest;
      ManifestValidationReport report;
      std::string error;
      PreparedManifestValidationOptions options;
      options.expectedVideoCount = 0;
      CHECK_MSG(parsePreparedMovieManifest(buildCompactManifestJson({remux}),
                                           "compact-remux", &manifest, &report,
                                           options, &error),
                error + "\n" + formatManifestValidationReport(report));
      CHECK(report.ok);
      CHECK(report.remuxFaststartCount == 1);
      CHECK(manifest.videos.size() == 1);
      if (!manifest.videos.empty()) {
        const PreparedMovieInfo& m = manifest.videos[0];
        CHECK(!m.input.faststart);
        CHECK(m.output.faststart);
        CHECK(m.output.hasCtts);
        CHECK(m.verify.noCtts == -1);
        CHECK(m.verify.hasNoCttsField);
        CHECK(m.hasFfmpegArgs);
        CHECK(m.ffmpegArgs.size() == 6);
      }
    }

    // No-audio entry omits audio_* fields and validates.
    {
      CompactMovieSpec silent;
      silent.filename = "T_FAM_RULE_CUTIN.mp4";
      silent.category = "Fam";
      silent.hasAudio = false;
      const std::string json = buildCompactManifestJson({silent});
      CHECK(!containsText(json, "audio_codec"));
      PreparedManifest manifest;
      ManifestValidationReport report;
      std::string error;
      PreparedManifestValidationOptions options;
      options.expectedVideoCount = 0;
      CHECK_MSG(parsePreparedMovieManifest(json, "compact-silent", &manifest,
                                           &report, options, &error),
                error + "\n" + formatManifestValidationReport(report));
      CHECK(report.ok);
      CHECK(report.audioTrackCount == 0);
      CHECK(manifest.videos.size() == 1 && !manifest.videos[0].output.hasAudio);
      CHECK(manifest.videos[0].output.audioCodec.empty());
    }

    // Output PS4 H.264 limits.
    {
      CompactMovieSpec copy;
      copy.width = 2560;
      copy.height = 1440;
      expectFailure("compact-copy-over-1080p",
                    buildCompactManifestJson({copy}), "1920x1080",
                    [] {
                      PreparedManifestValidationOptions o;
                      o.expectedVideoCount = 0;
                      return o;
                    }());
    }
    {
      CompactMovieSpec transcode;
      transcode.action = "transcode";
      transcode.level = 50;
      expectFailure("compact-transcode-level",
                    buildCompactManifestJson({transcode}), "level 4.2",
                    [] {
                      PreparedManifestValidationOptions o;
                      o.expectedVideoCount = 0;
                      return o;
                    }());
    }

    // Transcode with ctts / bad no_ctts.
    {
      CompactMovieSpec transcode;
      transcode.filename = "T_EVENT_TRANSCODE_A.mp4";
      transcode.action = "transcode";
      const std::string json = buildCompactManifestJson({transcode});
      expectFailure(
          "compact-transcode-has-ctts",
          replaceFirstOrDie(json, "\"has_ctts\":false", "\"has_ctts\":true",
                            "compact-transcode-has-ctts"),
          "must not contain ctts",
          [] {
            PreparedManifestValidationOptions o;
            o.expectedVideoCount = 0;
            return o;
          }());
      expectFailure(
          "compact-transcode-no-ctts-false",
          replaceFirstOrDie(json, "\"no_ctts\":true", "\"no_ctts\":false",
                            "compact-transcode-no-ctts-false"),
          "no_ctts",
          [] {
            PreparedManifestValidationOptions o;
            o.expectedVideoCount = 0;
            return o;
          }());
    }

    // Two-entry pack: digest matches computePreparedPackDigest.
    {
      CompactMovieSpec a;
      a.filename = "T_EVENT_COMPACT_A.mp4";
      CompactMovieSpec b;
      b.filename = "T_PLAYER_TRANSCODE_B.mp4";
      b.category = "Player";
      b.action = "transcode";
      PreparedManifest manifest;
      ManifestValidationReport report;
      std::string error;
      PreparedManifestValidationOptions options;
      options.expectedVideoCount = 0;
      CHECK_MSG(parsePreparedMovieManifest(
                    buildCompactManifestJson({a, b}), "compact-two",
                    &manifest, &report, options, &error),
                error + "\n" + formatManifestValidationReport(report));
      CHECK(report.ok);
      CHECK(report.videosChecked == 2);
      CHECK(report.copyCount == 1);
      CHECK(report.transcodeCount == 1);
      std::string digest;
      std::string digestError;
      CHECK(computePreparedPackDigest(manifest, &digest, &digestError));
      CHECK(digest == report.computedPackDigest);
      CHECK(digest == manifest.summary.packDigestSha256);
      // Duplicate filename rejection during validation.
      CompactMovieSpec dup = a;
      PreparedManifest dupManifest;
      ManifestValidationReport dupReport;
      std::string dupError;
      CHECK(!parsePreparedMovieManifest(buildCompactManifestJson({a, dup}),
                                        "compact-dup", &dupManifest,
                                        &dupReport, options, &dupError));
      CHECK(containsText(formatManifestValidationReport(dupReport),
                         "duplicate filename"));
    }
  }
}

void testCatalog() {
  PreparedManifest manifest;
  ManifestValidationReport report;
  std::string error;
  CHECK_MSG(loadPreparedMovieManifest(DG_PREPARED_MANIFEST_PATH, &manifest,
                                      &report, PreparedManifestValidationOptions{},
                                      &error),
            error);

  MovieCatalog catalog;
  CHECK_MSG(MovieCatalog::build(manifest, &catalog, &error), error);
  CHECK(!catalog.empty());
  CHECK(catalog.size() == 85);
  CHECK(catalog.manifest().videos.size() == 85);

  // Every committed entry is reachable through all lookup keys.
  for (const PreparedMovieInfo& m : manifest.videos) {
    const PreparedMovieInfo* hit = catalog.byIndex(m.index);
    CHECK(hit != nullptr);
    if (hit != nullptr) {
      CHECK(hit->filename == m.filename);
      CHECK(hit->logicalId == m.logicalId);
    }
    hit = catalog.byFilename(m.filename);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.byFilename(toLowerCopy(m.filename));
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.byLogicalId(m.logicalId);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.byLogicalId(toLowerCopy(m.logicalId));
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.byApp0Path(m.app0Path);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.byOutputRelpath(m.outputRelpath);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.bySourceRelpath(m.sourceRelpath);
    CHECK(hit != nullptr && hit->index == m.index);

    CHECK(catalog.find(std::to_string(m.index)) ==
          catalog.byIndex(m.index));
    hit = catalog.find(m.filename);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.find(m.logicalId);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.find(m.app0Path);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.find(m.outputRelpath);
    CHECK(hit != nullptr && hit->index == m.index);
    hit = catalog.find(m.sourceRelpath);
    CHECK(hit != nullptr && hit->index == m.index);
  }

  // UE object-form logical IDs, stems, path basenames and edge cases.
  const PreparedMovieInfo* hit =
      catalog.find("/Game/Bacchus/Movie/Event/T_EVENT_010_090");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find(
      "/Game/Bacchus/Movie/Event/T_EVENT_010_090.T_EVENT_010_090");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find("/Game/Bacchus/Movie/Event/T_EVENT_010_090.uasset");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find("/Game/Bacchus/Movie/Event/T_EVENT_010_090.mp4");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find("T_EVENT_010_090");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find("C:/some/dir/T_EVENT_010_090.mp4");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find("  T_EVENT_010_090.mp4  ");
  CHECK(hit != nullptr && hit->index == 0);
  hit = catalog.find("84");
  CHECK(hit != nullptr && hit->index == 84 &&
        hit->filename == "T_PRERENDER_PUNISHMENT.mp4");
  hit = catalog.find("/app0/movies/movie_84.mp4");
  CHECK(hit != nullptr && hit->index == 84);
  hit = catalog.find("movies/movie_84.mp4");
  CHECK(hit != nullptr && hit->index == 84);
  CHECK(catalog.find("85") == nullptr);
  CHECK(catalog.find("-1") == nullptr);
  CHECK(catalog.find("") == nullptr);
  CHECK(catalog.find("does_not_exist.mp4") == nullptr);
  CHECK(catalog.find("/Game/Bacchus/Movie/Event/Nope") == nullptr);
  CHECK(catalog.find("/app0/movies/nope.mp4") == nullptr);
  CHECK(catalog.byIndex(85) == nullptr);
  CHECK(catalog.byFilename("nope.mp4") == nullptr);
  CHECK(catalog.byLogicalId("/Game/Nope") == nullptr);
  CHECK(catalog.byApp0Path("/app0/nope") == nullptr);

  // Categories.
  const std::vector<std::string> cats = catalog.categories();
  CHECK(cats.size() == 4);
  CHECK(cats.size() == 4 && cats[0] == "Event" && cats[1] == "Fam" &&
        cats[2] == "Logo" && cats[3] == "Player");
  const std::map<std::string, size_t> counts = catalog.categoryCounts();
  CHECK(counts.size() == 4);
  CHECK(counts.at("Event") == 14);
  CHECK(counts.at("Fam") == 54);
  CHECK(counts.at("Logo") == 3);
  CHECK(counts.at("Player") == 14);
  const std::vector<const PreparedMovieInfo*> fams = catalog.byCategory("fam");
  CHECK(fams.size() == 54);
  bool ascending = true;
  for (size_t i = 1; i < fams.size(); ++i) {
    if (fams[i - 1]->index >= fams[i]->index) {
      ascending = false;
    }
  }
  CHECK(ascending);
  CHECK(catalog.byCategory("unknown").empty());

  // Duplicate / invalid replicas must fail with a clear error.
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest empty;
    CHECK(!MovieCatalog::build(empty, &bad, &buildError));
    CHECK(containsText(buildError, "no movies"));
    CHECK(!MovieCatalog::build(manifest, nullptr, &buildError));
  }
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest dup = manifest;
    dup.videos[1].filename = dup.videos[0].filename;
    CHECK(!MovieCatalog::build(dup, &bad, &buildError));
    CHECK(containsText(buildError, "duplicate filename"));
  }
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest dup = manifest;
    dup.videos[1].index = dup.videos[0].index;
    CHECK(!MovieCatalog::build(dup, &bad, &buildError));
    CHECK(containsText(buildError, "duplicate index"));
  }
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest dup = manifest;
    dup.videos[1].logicalId = dup.videos[0].logicalId;
    CHECK(!MovieCatalog::build(dup, &bad, &buildError));
    CHECK(containsText(buildError, "duplicate logical ID"));
  }
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest dup = manifest;
    dup.videos[1].outputRelpath = dup.videos[0].outputRelpath;
    CHECK(!MovieCatalog::build(dup, &bad, &buildError));
    CHECK(containsText(buildError, "duplicate output relpath"));
  }
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest dup = manifest;
    dup.videos[1].app0Path = dup.videos[0].app0Path;
    CHECK(!MovieCatalog::build(dup, &bad, &buildError));
    CHECK(containsText(buildError, "duplicate app0 path"));
  }
  {
    MovieCatalog bad;
    std::string buildError;
    PreparedManifest dup = manifest;
    dup.videos[0].filename.clear();
    CHECK(!MovieCatalog::build(dup, &bad, &buildError));
    CHECK(containsText(buildError, "empty filename"));
  }
}

void testPathResolution() {
  PreparedManifest manifest;
  ManifestValidationReport report;
  std::string error;
  CHECK_MSG(loadPreparedMovieManifest(DG_PREPARED_MANIFEST_PATH, &manifest,
                                      &report, PreparedManifestValidationOptions{},
                                      &error),
            error);
  const PreparedMovieInfo& m0 = manifest.videos[0];
  const PreparedMovieInfo& m1 = manifest.videos[1];

  TempDir dir("paths");
  const std::filesystem::path root = dir.path() / "app0";
  std::error_code ec;
  std::filesystem::create_directories(root / "movies", ec);
  writeFile((root / "movies" / "movie_00.mp4").string(), "dummy-payload");

  VideoPathConfig cfg;
  cfg.app0Root = root.string();
  cfg.app0Mount = "/app0";
  const ResolvedMoviePath r0 = resolvePreparedMoviePath(m0, cfg);
  CHECK_MSG(r0.ok, r0.error);
  CHECK(r0.exists);
  CHECK(r0.app0Path == "/app0/movies/movie_00.mp4");
  CHECK(r0.relativePath == "movies/movie_00.mp4");
  const std::string expectedFs =
      (root / "movies" / "movie_00.mp4").lexically_normal().generic_string();
  CHECK(r0.filesystemPath == expectedFs);
  CHECK(containsText(r0.filesystemPath, "/movies/movie_00.mp4"));
  CHECK(r0.error.empty());

  // Missing payload still resolves, with exists=false.
  const ResolvedMoviePath r1 = resolvePreparedMoviePath(m1, cfg);
  CHECK_MSG(r1.ok, r1.error);
  CHECK(!r1.exists);
  CHECK(r1.filesystemPath ==
        (root / "movies" / "movie_01.mp4").lexically_normal().generic_string());

  // Trailing slash on mount and empty mount (defaults to /app0) are accepted.
  {
    VideoPathConfig slashCfg = cfg;
    slashCfg.app0Mount = "/app0/";
    const ResolvedMoviePath r = resolvePreparedMoviePath(m0, slashCfg);
    CHECK_MSG(r.ok, r.error);
    CHECK(r.exists);
  }
  {
    VideoPathConfig defaultMount = cfg;
    defaultMount.app0Mount.clear();
    const ResolvedMoviePath r = resolvePreparedMoviePath(m0, defaultMount);
    CHECK_MSG(r.ok, r.error);
    CHECK(r.exists);
  }

  // Unconfigured root.
  {
    VideoPathConfig emptyRoot;
    const ResolvedMoviePath r = resolvePreparedMoviePath(m0, emptyRoot);
    CHECK(!r.ok);
    CHECK(!r.exists);
    CHECK(containsText(r.error, "app0Root"));
  }
  // Invalid mount.
  {
    VideoPathConfig badMount = cfg;
    badMount.app0Mount = "app0";
    const ResolvedMoviePath r = resolvePreparedMoviePath(m0, badMount);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "app0Mount"));
  }
  // Mount mismatch vs manifest app0 path.
  {
    VideoPathConfig otherMount = cfg;
    otherMount.app0Mount = "/data/app0";
    const ResolvedMoviePath r = resolvePreparedMoviePath(m0, otherMount);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "does not match expected '/data/app0/movies/"
                                "movie_00.mp4'"));
  }
  // Unsafe relpaths and app0 mismatches.
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "movies/../movie_00.mp4";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "traversal"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "movies/./movie_00.mp4";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "traversal"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "movies\\movie_00.mp4";
    bad.app0Path = "/app0/movies\\movie_00.mp4";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "'/' separators"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "/movies/movie_00.mp4";
    bad.app0Path = "/app0/movies/movie_00.mp4";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "must be relative"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "C:/movies/movie_00.mp4";
    bad.app0Path = "/app0/C:/movies/movie_00.mp4";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "drive-qualified"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "movies//movie_00.mp4";
    bad.app0Path = "/app0/movies//movie_00.mp4";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "empty component"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath.clear();
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "output_relpath is empty"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = std::string("movies/movie_00.mp4") + '\0' + "x";
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "NUL byte"));
  }
  {
    PreparedMovieInfo bad = m0;
    bad.outputRelpath = "movies/movie_01.mp4";
    // app0Path still says movie_00.mp4.
    const ResolvedMoviePath r = resolvePreparedMoviePath(bad, cfg);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "does not match expected"));
  }
  {
    VideoPathConfig nulRoot = cfg;
    nulRoot.app0Root = std::string("C:/tmp") + '\0' + "x";
    const ResolvedMoviePath r = resolvePreparedMoviePath(m0, nulRoot);
    CHECK(!r.ok);
    CHECK(containsText(r.error, "NUL byte"));
  }
}

}  // namespace

void runRuntimeFoundationTests() {
  testSha256();
  testCommittedManifest();
  testManifestMutations();
  testCatalog();
  testPathResolution();
}

}  // namespace dg::runtime::test

int main(int argc, char** argv) {
  using namespace dg::runtime::test;
  std::string timingReportPath;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--timing-report" && i + 1 < argc) {
      timingReportPath = argv[++i];
    }
  }

  const int beforeFoundation = g_failures;
  runRuntimeFoundationTests();
  const int foundationFailures = g_failures - beforeFoundation;

  const int beforeService = g_failures;
  runServiceLifecycleTests();
  const int lifecycleFailures = g_failures - beforeService;

  const int beforeFade = g_failures;
  runServiceFadeLoopErrorTests();
  const int fadeFailures = g_failures - beforeFade;

  const int beforeRenderer = g_failures;
  runServiceRendererTests();
  const int rendererFailures = g_failures - beforeRenderer;

  const int beforeAudio = g_failures;
  runAudioModeTests();
  const int audioFailures = g_failures - beforeAudio;

  const int beforeAvRuntime = g_failures;
  runAvRuntimeTests();
  const int avRuntimeFailures = g_failures - beforeAvRuntime;

  std::ostringstream report;
  report << "r21_runtime_tests\n";
  report << "checks=" << g_checks << "\n";
  report << "failures=" << g_failures << "\n";
  report << "foundation_failures=" << foundationFailures << "\n";
  report << "lifecycle_failures=" << lifecycleFailures << "\n";
  report << "fade_loop_error_failures=" << fadeFailures << "\n";
  report << "renderer_failures=" << rendererFailures << "\n";
  report << "audio_failures=" << audioFailures << "\n";
  report << "av_runtime_failures=" << avRuntimeFailures << "\n";
  report << "r25_av_runtime_session_hash=" << g_av_runtime_session_hash << "\n";
  report << "prepared_manifest_sha256="
         << "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
         << "\n";
  report << "pack_digest="
         << "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
         << "\n";
  g_timingReport = report.str();

  if (!timingReportPath.empty()) {
    std::ofstream out(timingReportPath, std::ios::binary | std::ios::trunc);
    out << g_timingReport;
  }
  std::cout << g_timingReport;
  std::cout << (g_failures == 0 ? "ALL TESTS PASSED\n" : "TESTS FAILED\n");
  return g_failures == 0 ? 0 : 1;
}
