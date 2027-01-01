// Fail-closed manifest-vs-payload verification for prepared movie packs
// (fix05, agent-1). See runtime/video_payload_verify.h.
#include "runtime/video_payload_verify.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <string_view>
#include <utility>
#include <vector>

#include "runtime/sha256.h"
#include "video/mp4_demuxer.h"

namespace dg::runtime {
namespace {

namespace fs = std::filesystem;

constexpr size_t kHashChunkBytes = 64 * 1024;

std::string toLowerAscii(std::string_view input) {
  std::string out(input);
  for (char& c : out) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return out;
}

std::string formatDouble(double value, int precision = 6) {
  std::ostringstream out;
  out << std::fixed << std::setprecision(precision) << value;
  return out.str();
}

uint32_t readBe32(const uint8_t* p) noexcept {
  return (static_cast<uint32_t>(p[0]) << 24) |
         (static_cast<uint32_t>(p[1]) << 16) |
         (static_cast<uint32_t>(p[2]) << 8) | static_cast<uint32_t>(p[3]);
}

bool isPrintableFourcc(const uint8_t* p) noexcept {
  for (int i = 0; i < 4; ++i) {
    if (p[i] < 0x20 || p[i] > 0x7e) {
      return false;
    }
  }
  return true;
}

std::string fourccText(const uint8_t* p) {
  std::string out;
  out.reserve(4);
  for (int i = 0; i < 4; ++i) {
    const uint8_t c = p[i];
    out.push_back((c >= 0x20 && c <= 0x7e) ? static_cast<char>(c) : '?');
  }
  return out;
}

bool hashPayloadFile(const std::string& path, uint64_t* sizeOut,
                     std::string* shaOut, uint8_t header[12],
                     size_t* headerBytes, std::string* error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    *error = "cannot open payload file: " + path;
    return false;
  }
  std::vector<char> buffer(kHashChunkBytes);
  Sha256 sha;
  uint64_t total = 0;
  size_t headerFilled = 0;
  std::memset(header, 0, 12);
  for (;;) {
    in.read(buffer.data(), static_cast<std::streamsize>(buffer.size()));
    const std::streamsize got = in.gcount();
    if (got > 0) {
      const size_t bytes = static_cast<size_t>(got);
      sha.update(buffer.data(), bytes);
      if (headerFilled < 12) {
        const size_t take = std::min<size_t>(12 - headerFilled, bytes);
        std::memcpy(header + headerFilled, buffer.data(), take);
        headerFilled += take;
      }
      total += static_cast<uint64_t>(bytes);
    }
    if (in.bad()) {
      *error = "read error on payload file: " + path;
      return false;
    }
    if (in.eof()) {
      break;
    }
    if (!in) {
      *error = "read error on payload file: " + path;
      return false;
    }
  }
  *sizeOut = total;
  *shaOut = sha.finalHex();
  *headerBytes = headerFilled;
  return true;
}

void addMismatch(PayloadVerifyResult* result, const std::string& message) {
  result->mismatches.push_back(message);
}

void compareDuration(PayloadVerifyResult* result, const char* field,
                     double expected, double actual, double tolerance) {
  const double diff = std::fabs(actual - expected);
  if (!std::isfinite(actual) || diff > tolerance + 1e-9) {
    addMismatch(result, std::string(field) + ": manifest=" +
                             formatDouble(expected) + " payload=" +
                             formatDouble(actual) + " (delta=" +
                             formatDouble(diff) + " tolerance=" +
                             formatDouble(tolerance) + ")");
  }
}

void verifyVideoTrack(const PreparedMovieInfo& movie,
                      const dg::video::Mp4VideoTrackInfo& v,
                      const PayloadVerifyOptions& options,
                      PayloadVerifyResult* result) {
  const PreparedStreamInfo& out = movie.output;
  result->videoChecked = true;
  result->actualWidth = v.width;
  result->actualHeight = v.height;
  result->actualNbFrames = v.sampleCount;
  result->actualFps = v.fps;
  result->actualDurationSeconds = v.durationSeconds;
  result->actualKeyframeCount = v.keyframeCount;
  result->actualVideoCodec = v.codec;

  if (out.width != 0 && v.width != out.width) {
    addMismatch(result, "width: manifest=" + std::to_string(out.width) +
                            " payload=" + std::to_string(v.width));
  }
  if (out.height != 0 && v.height != out.height) {
    addMismatch(result, "height: manifest=" + std::to_string(out.height) +
                            " payload=" + std::to_string(v.height));
  }
  if (out.nbFrames != 0 && v.sampleCount != out.nbFrames) {
    addMismatch(result, "nb_frames: manifest=" +
                            std::to_string(out.nbFrames) +
                            " payload=" + std::to_string(v.sampleCount));
  }
  double expectedFps = out.fps;
  if (!(expectedFps > 0.0) && out.fpsNumerator != 0 &&
      out.fpsDenominator != 0) {
    expectedFps = static_cast<double>(out.fpsNumerator) /
                  static_cast<double>(out.fpsDenominator);
  }
  if (expectedFps > 0.0 && options.verifyVideo) {
    if (!std::isfinite(v.fps) ||
        std::fabs(v.fps - expectedFps) > options.fpsTolerance + 1e-9) {
      addMismatch(result, "fps: manifest=" + formatDouble(expectedFps, 3) +
                              " payload=" + formatDouble(v.fps, 3) +
                              " (tolerance=" +
                              formatDouble(options.fpsTolerance, 3) + ")");
    }
  }
  if (out.durationSeconds > 0.0) {
    compareDuration(result, "duration", out.durationSeconds,
                    v.durationSeconds, options.durationToleranceSeconds);
  }
  if (out.syncSamples != 0 && v.keyframeCount != out.syncSamples) {
    addMismatch(result, "sync_samples: manifest=" +
                            std::to_string(out.syncSamples) +
                            " payload=" + std::to_string(v.keyframeCount));
  }
  if (!out.videoCodec.empty()) {
    const std::string expected = toLowerAscii(out.videoCodec);
    const std::string actual = toLowerAscii(v.codec);
    const bool h264Match =
        expected == "h264" && (actual == "avc1" || actual == "avc3");
    if (!h264Match && expected != actual) {
      addMismatch(result, "video_codec: manifest=" + out.videoCodec +
                              " payload=" + v.codec);
    }
  }
  if (options.verifyProfileLevel) {
    uint8_t profileIdc = 0;
    uint8_t levelIdc = 0;
    const bool parsed = !v.sps.empty() &&
                        parseH264SpsProfileLevel(v.sps.front(), &profileIdc,
                                                 &levelIdc);
    if (parsed) {
      result->actualProfile = h264ProfileName(profileIdc);
      result->actualLevel = levelIdc;
      if (!out.profile.empty()) {
        std::string expected = toLowerAscii(out.profile);
        const std::string actual = toLowerAscii(result->actualProfile);
        const bool baselineAlias =
            (expected == "constrained baseline" && actual == "baseline");
        if (!baselineAlias && expected != actual) {
          addMismatch(result, "profile: manifest=" + out.profile +
                                  " payload=" + result->actualProfile +
                                  " (profile_idc=" +
                                  std::to_string(profileIdc) + ")");
        }
      }
      if (out.level != 0 && levelIdc != out.level) {
        addMismatch(result, "level: manifest=" + std::to_string(out.level) +
                                " payload=" + std::to_string(levelIdc));
      }
    } else if (!out.profile.empty() || out.level != 0) {
      addMismatch(result,
                  "profile/level: cannot parse avcC SPS profile_idc/level_idc "
                  "(manifest=" +
                      out.profile + "@L" + std::to_string(out.level) + ")");
    }
  }
}

void verifyAudioTrack(const PreparedMovieInfo& movie,
                      const dg::video::Mp4AudioTrackInfo& a,
                      const PayloadVerifyOptions& options,
                      PayloadVerifyResult* result) {
  const PreparedStreamInfo& out = movie.output;
  result->audioChecked = true;
  result->actualHasAudio = a.present;
  if (a.present) {
    result->actualAudioCodec = a.codec;
    result->actualAudioSampleRate = a.sampleRate;
    result->actualAudioChannels = a.channels;
    result->actualAudioDurationSeconds = a.durationSeconds;
    result->actualAudioAacLc = a.aacLc;
  }

  if (!out.hasAudio) {
    if (a.present) {
      addMismatch(result,
                  "has_audio: manifest=false payload=true (" + a.codec + " " +
                      std::to_string(a.sampleRate) + "Hz " +
                      std::to_string(a.channels) + "ch)");
    }
    return;
  }

  if (!a.present) {
    addMismatch(result, "has_audio: manifest=true payload=false");
    return;
  }
  if (out.audioSampleRate != 0 && a.sampleRate != out.audioSampleRate) {
    addMismatch(result,
                "audio_sample_rate: manifest=" +
                    std::to_string(out.audioSampleRate) +
                    " payload=" + std::to_string(a.sampleRate));
  }
  if (out.audioChannels != 0 && a.channels != out.audioChannels) {
    addMismatch(result, "audio_channels: manifest=" +
                            std::to_string(out.audioChannels) +
                            " payload=" + std::to_string(a.channels));
  }
  if (!out.audioCodec.empty()) {
    const std::string expected = toLowerAscii(out.audioCodec);
    const std::string actual = toLowerAscii(a.codec);
    const bool aacMatch =
        expected == "aac" && (actual == "aac-lc" || actual == "aac");
    if (!aacMatch && expected != actual) {
      addMismatch(result, "audio_codec: manifest=" + out.audioCodec +
                              " payload=" + a.codec);
    }
  }
  if (!out.audioProfile.empty()) {
    const std::string expected = toLowerAscii(out.audioProfile);
    if (expected == "lc") {
      if (!a.aacLc) {
        addMismatch(result, "audio_profile: manifest=LC payload=not-AAC-LC "
                            "(audioObjectType=" +
                                std::to_string(a.audioObjectType) + ")");
      }
    } else if (out.audioCodec.empty() || expected != toLowerAscii(a.codec)) {
      addMismatch(result, "audio_profile: manifest=" + out.audioProfile +
                              " payload codec=" + a.codec);
    }
  }
  if (out.audioDurationSeconds > 0.0) {
    compareDuration(result, "audio_duration", out.audioDurationSeconds,
                    a.durationSeconds, options.durationToleranceSeconds);
  }
}

}  // namespace

const char* h264ProfileName(uint8_t profileIdc) noexcept {
  switch (profileIdc) {
    case 44:
      return "CAVLC 4:4:4";
    case 66:
      return "Baseline";
    case 77:
      return "Main";
    case 88:
      return "Extended";
    case 100:
      return "High";
    case 110:
      return "High 10";
    case 122:
      return "High 4:2:2";
    case 244:
      return "High 4:4:4 Predictive";
    default:
      return "unknown";
  }
}

bool parseH264SpsProfileLevel(const std::vector<uint8_t>& sps,
                              uint8_t* profileIdc, uint8_t* levelIdc) noexcept {
  if (profileIdc == nullptr || levelIdc == nullptr) {
    return false;
  }
  // avcC stores the SPS NAL unit including its 1-byte NAL header (type 7).
  size_t offset = 0;
  if (!sps.empty() && (sps[0] & 0x1fu) == 7u) {
    offset = 1;
  }
  if (sps.size() < offset + 3) {
    return false;
  }
  *profileIdc = sps[offset];
  *levelIdc = sps[offset + 2];
  return true;
}

std::string PayloadVerifyResult::describe() const {
  if (!error.empty() || !mismatches.empty()) {
    std::ostringstream out;
    if (!error.empty()) {
      out << error;
    }
    if (!mismatches.empty()) {
      if (!error.empty()) {
        out << "; ";
      }
      out << mismatches.size() << " manifest/payload mismatch"
          << (mismatches.size() == 1 ? "" : "es") << ": ";
      for (size_t i = 0; i < mismatches.size(); ++i) {
        if (i != 0) {
          out << "; ";
        }
        out << mismatches[i];
      }
    }
    return out.str();
  }
  if (!ok) {
    return "payload verification failed";
  }
  if (!inspected) {
    return std::string("non-ISO-BMFF payload accepted without media "
                       "inspection") +
           (isDgfv ? " (DGFV)" : "");
  }
  std::ostringstream out;
  out << "payload verified: " << actualWidth << "x" << actualHeight << " "
      << actualNbFrames << " frames " << formatDouble(actualFps, 3) << " fps "
      << formatDouble(actualDurationSeconds, 6) << " s " << actualProfile
      << "@L" << actualLevel;
  if (actualHasAudio) {
    out << " audio=" << actualAudioCodec << "/" << actualAudioSampleRate
        << "Hz/" << actualAudioChannels << "ch/"
        << formatDouble(actualAudioDurationSeconds, 6) << "s";
  } else {
    out << " audio=none";
  }
  return out.str();
}

std::string PayloadVerifyResult::formatReport() const {
  std::ostringstream out;
  out << "ok=" << (ok ? "true" : "false")
      << " inspected=" << (inspected ? "true" : "false")
      << " iso_bmff=" << (isIsoBmff ? "true" : "false")
      << " dgfv=" << (isDgfv ? "true" : "false") << "\n";
  out << "bytes=" << actualBytes << " sha256=" << actualSha256 << "\n";
  if (!error.empty()) {
    out << "error=" << error << "\n";
  }
  for (const std::string& mismatch : mismatches) {
    out << "mismatch: " << mismatch << "\n";
  }
  return out.str();
}

PayloadVerifyResult verifyPreparedMoviePayload(
    const PreparedMovieInfo& movie, const std::string& filesystemPath,
    const PayloadVerifyOptions& options) {
  PayloadVerifyResult result;
  const PreparedStreamInfo& out = movie.output;

  std::error_code ec;
  if (!fs::is_regular_file(fs::path(filesystemPath), ec)) {
    result.error = "payload file is missing or not a regular file: " +
                   filesystemPath;
    return result;
  }

  uint64_t actualBytes = 0;
  std::string actualSha;
  uint8_t header[12] = {};
  size_t headerBytes = 0;
  std::string ioError;
  if (!hashPayloadFile(filesystemPath, &actualBytes, &actualSha, header,
                       &headerBytes, &ioError)) {
    result.error = ioError;
    return result;
  }
  result.actualBytes = actualBytes;
  result.actualSha256 = actualSha;

  if (options.verifyBytes && out.bytes != 0) {
    result.bytesChecked = true;
    if (actualBytes != out.bytes) {
      addMismatch(&result, "bytes: manifest=" + std::to_string(out.bytes) +
                               " payload=" + std::to_string(actualBytes));
    }
  }
  if (options.verifySha256 && !out.sha256.empty()) {
    result.sha256Checked = true;
    if (actualSha != out.sha256) {
      addMismatch(&result, "sha256: manifest=" + out.sha256 +
                               " payload=" + actualSha);
    }
  }

  result.isDgfv = headerBytes >= 4 && std::memcmp(header, "DGFV", 4) == 0;
  const uint32_t firstBoxSize = readBe32(header);
  // ISO-BMFF boxes carry a 32-bit size (or 1 meaning a 64-bit largesize
  // follows) and a printable four-character type.
  result.isIsoBmff =
      !result.isDgfv && headerBytes >= 8 && isPrintableFourcc(header + 4) &&
      (firstBoxSize == 1 ||
       (firstBoxSize >= 8 && firstBoxSize <= actualBytes));

  if (result.isDgfv && !options.requireIsoBmff) {
    result.inspected = false;
    result.ok = result.mismatches.empty() && result.error.empty();
    return result;
  }
  if (!result.isIsoBmff) {
    if (result.isDgfv) {
      result.error =
          "payload is a synthetic DGFV clip, not an ISO-BMFF MP4 movie "
          "(requireIsoBmff=true)";
    } else {
      result.error = "payload is not an ISO-BMFF MP4 movie (header=" +
                     fourccText(header + 4) + ")";
    }
    return result;
  }

  dg::video::Mp4Demuxer demuxer;
  std::string demuxError;
  if (!demuxer.openFile(filesystemPath, &demuxError)) {
    result.error = "ISO-BMFF parse failed: " + demuxError;
    return result;
  }
  result.inspected = true;

  if (options.verifyVideo) {
    verifyVideoTrack(movie, demuxer.video(), options, &result);
  }
  if (options.verifyAudio) {
    verifyAudioTrack(movie, demuxer.audio(), options, &result);
  }
  result.ok = result.mismatches.empty() && result.error.empty();
  return result;
}

ManifestPayloadVerifySummary verifyPreparedManifestPayloads(
    const PreparedManifest& manifest, const std::string& moviesRoot,
    const PayloadVerifyOptions& options) {
  ManifestPayloadVerifySummary summary;
  summary.total = manifest.videos.size();
  summary.entries.reserve(manifest.videos.size());
  VideoPathConfig paths;
  paths.app0Root = moviesRoot;
  paths.app0Mount = "/app0";
  for (const PreparedMovieInfo& movie : manifest.videos) {
    ManifestPayloadVerifyEntry entry;
    entry.index = movie.index;
    entry.filename = movie.filename;
    const ResolvedMoviePath resolved = resolvePreparedMoviePath(movie, paths);
    if (!resolved.ok) {
      entry.resolveError = resolved.error;
      ++summary.failed;
      summary.entries.push_back(std::move(entry));
      continue;
    }
    entry.path = resolved.filesystemPath;
    entry.result =
        verifyPreparedMoviePayload(movie, resolved.filesystemPath, options);
    if (entry.result.ok) {
      ++summary.passed;
    } else {
      ++summary.failed;
    }
    if (entry.result.inspected) {
      ++summary.inspected;
    } else if (entry.result.ok) {
      ++summary.nonIsoSkipped;
    }
    summary.entries.push_back(std::move(entry));
  }
  return summary;
}

}  // namespace dg::runtime
