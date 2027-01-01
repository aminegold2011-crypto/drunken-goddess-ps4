// Fail-closed manifest-vs-payload verification for prepared movie packs
// (fix05, agent-1).
//
// The runtime trusts prepared_movies_manifest.json for per-movie dimensions,
// frame counts, fps, duration, audio presence/format and byte identity. A
// staged package can pair payloads from a different preparation policy (for
// example bundle-uniform720-v2 payloads with the committed action-policy
// manifest: 19/85 records disagree in width/height/bytes/sha256/profile/level)
// or ship a truncated/tampered movie. This module verifies the actual payload
// against the manifest using only in-tree code (Sha256 + Mp4Demuxer), so the
// exact same check runs on host tests and on the PS4 target.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "runtime/video_service.h"

namespace dg::runtime {

struct PayloadVerifyOptions {
  // Compare file size with output.bytes (skipped when output.bytes == 0).
  bool verifyBytes = true;
  // Compare SHA-256 with output.sha256 (skipped when output.sha256 is empty).
  bool verifySha256 = true;
  // Parse the payload as ISO-BMFF and compare video metadata.
  bool verifyVideo = true;
  // Compare audio track presence/format/duration.
  bool verifyAudio = true;
  // Decode H.264 profile_idc/level_idc from the first avcC SPS and compare
  // with output.profile / output.level (skipped when the manifest omits them).
  bool verifyProfileLevel = true;
  // When true, a payload that is not a parseable ISO-BMFF movie (for example
  // the synthetic DGFV test clips) is a failure. When false, non-MP4 payloads
  // are accepted after the byte-level checks with inspected=false.
  bool requireIsoBmff = false;
  double fpsTolerance = 0.01;
  double durationToleranceSeconds = 0.01;
};

struct PayloadVerifyResult {
  bool ok = false;
  // True when the payload was parsed as ISO-BMFF and its media metadata was
  // compared with the manifest.
  bool inspected = false;
  bool bytesChecked = false;
  bool sha256Checked = false;
  bool videoChecked = false;
  bool audioChecked = false;

  uint64_t actualBytes = 0;
  std::string actualSha256;
  bool isIsoBmff = false;
  bool isDgfv = false;

  uint32_t actualWidth = 0;
  uint32_t actualHeight = 0;
  uint32_t actualNbFrames = 0;
  double actualFps = 0.0;
  double actualDurationSeconds = 0.0;
  uint32_t actualKeyframeCount = 0;
  std::string actualVideoCodec;
  std::string actualProfile;
  uint32_t actualLevel = 0;

  bool actualHasAudio = false;
  std::string actualAudioCodec;
  uint32_t actualAudioSampleRate = 0;
  uint32_t actualAudioChannels = 0;
  double actualAudioDurationSeconds = 0.0;
  bool actualAudioAacLc = false;

  // Field mismatches, e.g. "width: manifest=1920 payload=1280".
  std::vector<std::string> mismatches;

  // Fatal I/O or ISO-BMFF parse error (empty when the payload was inspected or
  // accepted as non-MP4). ok is false whenever error is non-empty.
  std::string error;

  // One-line outcome summary for logs and preload diagnostics.
  std::string describe() const;
  // Multiline report listing the error and every mismatch.
  std::string formatReport() const;
};

// Verifies `filesystemPath` against `movie.output`.
PayloadVerifyResult verifyPreparedMoviePayload(
    const PreparedMovieInfo& movie, const std::string& filesystemPath,
    const PayloadVerifyOptions& options = {});

// Maps an H.264 profile_idc (SPS byte after the NAL header) to the ffprobe
// profile name used in the manifest ("High", "Main", "Baseline", ...).
const char* h264ProfileName(uint8_t profileIdc) noexcept;

// Extracts profile_idc/level_idc from an SPS NAL unit as stored in avcC
// (length-prefixed, including the 1-byte NAL header).
bool parseH264SpsProfileLevel(const std::vector<uint8_t>& sps,
                              uint8_t* profileIdc, uint8_t* levelIdc) noexcept;

struct ManifestPayloadVerifyEntry {
  uint32_t index = 0;
  std::string filename;
  std::string path;
  PayloadVerifyResult result;
  std::string resolveError;
};

struct ManifestPayloadVerifySummary {
  size_t total = 0;
  size_t passed = 0;
  size_t failed = 0;
  size_t inspected = 0;
  size_t nonIsoSkipped = 0;
  std::vector<ManifestPayloadVerifyEntry> entries;
};

// Verifies every movie in `manifest` against its resolved payload under
// `moviesRoot` (the directory that corresponds to /app0, i.e. the parent of
// the movies/ subdir). `options` is forwarded to verifyPreparedMoviePayload.
ManifestPayloadVerifySummary verifyPreparedManifestPayloads(
    const PreparedManifest& manifest, const std::string& moviesRoot,
    const PayloadVerifyOptions& options = {});

}  // namespace dg::runtime
