// Prepared movie manifest parsing, validation and catalogs (task r21).
//
// Schema: dgps4.prepared-movies.v1 produced by e10
// (tools/ps4/prepare_movies.py) and consumed at runtime by VideoService.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "runtime/sha256.h"
#include "runtime/video_service.h"
#include "text/json_lite.h"

namespace dg::runtime {
namespace {

using dg::text::JsonParseError;
using dg::text::JsonValue;
using dg::text::parse_json;

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

std::string toLowerAscii(std::string_view input) {
  std::string out(input);
  for (char& c : out) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return out;
}

bool endsWithCaseInsensitive(std::string_view text, std::string_view suffix) {
  if (text.size() < suffix.size()) {
    return false;
  }
  return toLowerAscii(text.substr(text.size() - suffix.size())) ==
         toLowerAscii(suffix);
}

bool isLowerHexSha256(std::string_view text) {
  if (text.size() != 64) {
    return false;
  }
  for (const char c : text) {
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) {
      return false;
    }
  }
  return true;
}

std::string formatDouble(double value) {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6) << value;
  return out.str();
}

std::string zeroPad2(uint32_t value) {
  std::string text = std::to_string(value);
  if (text.size() < 2) {
    text.insert(0, 2 - text.size(), '0');
  }
  return text;
}

bool parseRational(std::string_view text, uint32_t* numerator,
                   uint32_t* denominator) {
  if (numerator == nullptr || denominator == nullptr) {
    return false;
  }
  const size_t slash = text.find('/');
  if (slash == std::string_view::npos || slash == 0 ||
      slash + 1 >= text.size() || text.find('/', slash + 1) != std::string_view::npos) {
    return false;
  }
  const auto parsePart = [](std::string_view part, uint32_t* out) {
    if (part.empty() || part.size() > 9) {
      return false;
    }
    uint64_t value = 0;
    for (const char c : part) {
      if (c < '0' || c > '9') {
        return false;
      }
      value = value * 10u + static_cast<uint64_t>(c - '0');
    }
    if (value > std::numeric_limits<uint32_t>::max()) {
      return false;
    }
    *out = static_cast<uint32_t>(value);
    return true;
  };
  return parsePart(text.substr(0, slash), numerator) &&
         parsePart(text.substr(slash + 1), denominator);
}

bool deriveLogicalIdFromSourceRelpath(std::string_view source,
                                      std::string* out) {
  if (out == nullptr) {
    return false;
  }
  out->clear();
  const std::string marker = "/Content/";
  const size_t pos = source.find(marker);
  if (pos == std::string_view::npos) {
    return false;
  }
  std::string_view rest = source.substr(pos + marker.size());
  if (rest.empty() || rest.front() == '/') {
    return false;
  }
  if (!endsWithCaseInsensitive(rest, ".mp4")) {
    return false;
  }
  rest.remove_suffix(4);
  if (rest.empty()) {
    return false;
  }
  *out = "/Game/" + std::string(rest);
  return true;
}

// Formats an output name pattern with a single {index} or {index:0Nd}
// placeholder (e.g. "movie_{index:02d}.mp4").
bool formatNamePattern(const std::string& pattern, uint32_t index,
                       std::string* out, std::string* error) {
  if (out == nullptr) {
    setError(error, "formatNamePattern: output is null");
    return false;
  }
  if (pattern.empty()) {
    setError(error, "name pattern is empty");
    return false;
  }
  const std::string marker = "{index";
  const size_t pos = pattern.find(marker);
  if (pos == std::string::npos) {
    setError(error, "name pattern '" + pattern +
                        "' does not contain an {index} placeholder");
    return false;
  }
  if (pattern.find(marker, pos + marker.size()) != std::string::npos) {
    setError(error, "name pattern '" + pattern +
                        "' contains more than one {index} placeholder");
    return false;
  }
  const size_t close = pattern.find('}', pos + marker.size());
  if (close == std::string::npos) {
    setError(error, "name pattern '" + pattern + "' has an unterminated {index");
    return false;
  }
  const std::string spec =
      pattern.substr(pos + marker.size(), close - (pos + marker.size()));
  uint32_t width = 0;
  if (!spec.empty()) {
    if (spec.size() < 3 || spec[0] != ':' || spec.back() != 'd') {
      setError(error, "unsupported index format specifier in name pattern '" +
                          pattern + "'");
      return false;
    }
    size_t k = 1;
    if (spec[k] == '0') {
      ++k;
    }
    const size_t digitEnd = spec.size() - 1;
    if (digitEnd <= k) {
      setError(error, "missing index width in name pattern '" + pattern + "'");
      return false;
    }
    for (size_t j = k; j < digitEnd; ++j) {
      if (spec[j] < '0' || spec[j] > '9') {
        setError(error,
                 "unsupported index format specifier in name pattern '" +
                     pattern + "'");
        return false;
      }
      width = width * 10u + static_cast<uint32_t>(spec[j] - '0');
      if (width > 12) {
        setError(error, "index width too large in name pattern '" + pattern +
                            "'");
        return false;
      }
    }
    if (width == 0) {
      setError(error, "index width must be > 0 in name pattern '" + pattern +
                          "'");
      return false;
    }
  }
  std::string digits = std::to_string(index);
  if (digits.size() < width) {
    digits.insert(0, static_cast<size_t>(width) - digits.size(), '0');
  }
  *out = pattern.substr(0, pos) + digits + pattern.substr(close + 1);
  return true;
}

std::string formatProfileLevel(const std::string& profile, uint32_t level) {
  return profile + "@L" + std::to_string(level / 10u) + "." +
         std::to_string(level % 10u);
}

std::string resolutionKey(uint32_t width, uint32_t height) {
  return std::to_string(width) + "x" + std::to_string(height);
}

// ---------------------------------------------------------------------------
// JSON field readers
// ---------------------------------------------------------------------------
struct JsonCursor {
  std::vector<std::string>* errors = nullptr;

  void err(const std::string& path, const std::string& message) const {
    if (errors != nullptr) {
      errors->push_back(path + ": " + message);
    }
  }
};

const JsonValue* memberObject(const JsonValue& obj, const std::string& path,
                              const char* key, JsonCursor& cur) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    cur.err(path, std::string("missing required object '") + key + "'");
    return nullptr;
  }
  if (!value->is_object()) {
    cur.err(path + "." + key, "must be an object");
    return nullptr;
  }
  return value;
}

std::string readStringField(const JsonValue& obj, const std::string& path,
                            const char* key, JsonCursor& cur) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    cur.err(path, std::string("missing required string '") + key + "'");
    return std::string();
  }
  if (!value->is_string()) {
    cur.err(path + "." + key, "must be a string");
    return std::string();
  }
  return value->string_value;
}

bool readBoolField(const JsonValue& obj, const std::string& path,
                   const char* key, JsonCursor& cur) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    cur.err(path, std::string("missing required boolean '") + key + "'");
    return false;
  }
  if (!value->is_bool()) {
    cur.err(path + "." + key, "must be a boolean");
    return false;
  }
  return value->bool_value;
}

double readNumberField(const JsonValue& obj, const std::string& path,
                       const char* key, JsonCursor& cur) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    cur.err(path, std::string("missing required number '") + key + "'");
    return 0.0;
  }
  if (!value->is_number()) {
    cur.err(path + "." + key, "must be a number");
    return 0.0;
  }
  if (!std::isfinite(value->number_value)) {
    cur.err(path + "." + key, "must be finite");
    return 0.0;
  }
  return value->number_value;
}

uint32_t readUint32Field(const JsonValue& obj, const std::string& path,
                         const char* key, JsonCursor& cur) {
  const double value = readNumberField(obj, path, key, cur);
  if (!std::isfinite(value) || value < 0.0 || std::floor(value) != value ||
      value > static_cast<double>(std::numeric_limits<uint32_t>::max())) {
    if (obj.find(key) != nullptr && obj.find(key)->is_number()) {
      cur.err(path + "." + key,
              "must be an integer in 0..4294967295");
    }
    return 0;
  }
  return static_cast<uint32_t>(value);
}

uint64_t readUint64Field(const JsonValue& obj, const std::string& path,
                         const char* key, JsonCursor& cur) {
  const double value = readNumberField(obj, path, key, cur);
  constexpr double kMaxExact = 9007199254740992.0;  // 2^53
  if (!std::isfinite(value) || value < 0.0 || std::floor(value) != value ||
      value > kMaxExact) {
    if (obj.find(key) != nullptr && obj.find(key)->is_number()) {
      cur.err(path + "." + key,
              "must be a non-negative integer exactly representable in JSON");
    }
    return 0;
  }
  return static_cast<uint64_t>(value);
}

std::vector<std::string> readStringArrayField(const JsonValue& obj,
                                              const std::string& path,
                                              const char* key,
                                              JsonCursor& cur) {
  std::vector<std::string> out;
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    cur.err(path, std::string("missing required array '") + key + "'");
    return out;
  }
  if (!value->is_array()) {
    cur.err(path + "." + key, "must be an array of strings");
    return out;
  }
  out.reserve(value->array_items.size());
  for (size_t i = 0; i < value->array_items.size(); ++i) {
    const JsonValue& item = value->array_items[i];
    if (!item.is_string()) {
      cur.err(path + "." + key + "[" + std::to_string(i) + "]",
              "must be a string");
      continue;
    }
    out.push_back(item.string_value);
  }
  return out;
}

std::map<std::string, uint32_t> readCountMapField(const JsonValue& obj,
                                                  const std::string& path,
                                                  const char* key,
                                                  JsonCursor& cur) {
  std::map<std::string, uint32_t> out;
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    cur.err(path, std::string("missing required object '") + key + "'");
    return out;
  }
  if (!value->is_object()) {
    cur.err(path + "." + key, "must be an object of name -> integer");
    return out;
  }
  for (const auto& entry : value->object_items) {
    if (!entry.second.is_number() || !std::isfinite(entry.second.number_value) ||
        entry.second.number_value < 0.0 ||
        std::floor(entry.second.number_value) != entry.second.number_value ||
        entry.second.number_value >
            static_cast<double>(std::numeric_limits<uint32_t>::max())) {
      cur.err(path + "." + key + "." + entry.first,
              "must be a non-negative integer");
      continue;
    }
    out[entry.first] = static_cast<uint32_t>(entry.second.number_value);
  }
  return out;
}

// ---------------------------------------------------------------------------
// Manifest JSON parsing (dgps4.prepared-movies.v1)
// ---------------------------------------------------------------------------
PreparedStreamInfo parseStreamInfo(const JsonValue& obj,
                                   const std::string& path, bool isOutput,
                                   JsonCursor& cur) {
  PreparedStreamInfo s;
  s.bytes = readUint64Field(obj, path, "bytes", cur);
  s.sha256 = readStringField(obj, path, "sha256", cur);
  s.width = readUint32Field(obj, path, "width", cur);
  s.height = readUint32Field(obj, path, "height", cur);
  s.videoCodec = readStringField(obj, path, "video_codec", cur);
  s.profile = readStringField(obj, path, "profile", cur);
  s.level = readUint32Field(obj, path, "level", cur);
  s.pixFmt = readStringField(obj, path, "pix_fmt", cur);
  const std::string fpsText = readStringField(obj, path, "fps", cur);
  s.fpsRational = fpsText;
  if (!fpsText.empty()) {
    if (!parseRational(fpsText, &s.fpsNumerator, &s.fpsDenominator) ||
        s.fpsDenominator == 0) {
      cur.err(path + ".fps",
              "invalid rational '" + fpsText + "' (expected positive num/den)");
    } else {
      s.fps = static_cast<double>(s.fpsNumerator) /
              static_cast<double>(s.fpsDenominator);
    }
  }
  s.nbFrames = readUint32Field(obj, path, "nb_frames", cur);
  s.durationSeconds = readNumberField(obj, path, "duration", cur);
  s.videoBitRate = readUint64Field(obj, path, "video_bit_rate", cur);
  s.faststart = readBoolField(obj, path, "faststart", cur);
  s.hasAudio = readBoolField(obj, path, "has_audio", cur);
  if (isOutput) {
    s.hasCtts = readBoolField(obj, path, "has_ctts", cur);
    s.syncSamples = readUint32Field(obj, path, "sync_samples", cur);
    s.topLevelBoxes = readStringArrayField(obj, path, "top_level_boxes", cur);
  }
  static const char* const kAudioKeys[] = {
      "audio_codec",      "audio_profile",      "audio_sample_rate",
      "audio_channels",   "audio_duration",     "audio_bit_rate"};
  if (s.hasAudio) {
    s.audioCodec = readStringField(obj, path, "audio_codec", cur);
    s.audioProfile = readStringField(obj, path, "audio_profile", cur);
    s.audioSampleRate = readUint32Field(obj, path, "audio_sample_rate", cur);
    s.audioChannels = readUint32Field(obj, path, "audio_channels", cur);
    s.audioDurationSeconds = readNumberField(obj, path, "audio_duration", cur);
    s.audioBitRate = readUint64Field(obj, path, "audio_bit_rate", cur);
  } else {
    for (const char* key : kAudioKeys) {
      if (obj.find(key) != nullptr) {
        cur.err(path, std::string("field '") + key +
                          "' must be omitted when has_audio is false");
      }
    }
  }
  return s;
}

PreparedVerifyInfo parseVerifyInfo(const JsonValue& obj,
                                   const std::string& path,
                                   JsonCursor& cur) {
  PreparedVerifyInfo v;
  v.probe = readBoolField(obj, path, "probe", cur);
  v.decode = readBoolField(obj, path, "decode", cur);
  v.faststart = readBoolField(obj, path, "faststart", cur);
  const JsonValue* noCtts = obj.find("no_ctts");
  if (noCtts == nullptr) {
    cur.err(path, "missing required field 'no_ctts'");
  } else if (noCtts->is_null()) {
    v.hasNoCttsField = true;
    v.noCtts = -1;
  } else if (noCtts->is_bool()) {
    v.hasNoCttsField = true;
    v.noCtts = noCtts->bool_value ? 1 : 0;
  } else {
    cur.err(path + ".no_ctts", "must be a boolean or null");
  }
  v.frames = readBoolField(obj, path, "frames", cur);
  v.fps = readBoolField(obj, path, "fps", cur);
  v.duration = readBoolField(obj, path, "duration", cur);
  v.audio = readBoolField(obj, path, "audio", cur);
  v.durationDeltaMs = readNumberField(obj, path, "duration_delta_ms", cur);
  v.decodeErrors = readStringArrayField(obj, path, "decode_errors", cur);
  v.errors = readStringArrayField(obj, path, "errors", cur);
  return v;
}

PreparedMovieInfo parseMovieInfo(const JsonValue& obj,
                                 const std::string& path, JsonCursor& cur) {
  PreparedMovieInfo m;
  m.index = readUint32Field(obj, path, "index", cur);
  m.filename = readStringField(obj, path, "filename", cur);
  m.category = readStringField(obj, path, "category", cur);
  m.sourceRelpath = readStringField(obj, path, "source_relpath", cur);
  m.outputRelpath = readStringField(obj, path, "output_relpath", cur);
  m.app0Path = readStringField(obj, path, "app0_path", cur);
  m.e04Action = readStringField(obj, path, "e04_action", cur);
  m.action = readStringField(obj, path, "action", cur);
  m.e04Reasons = readStringArrayField(obj, path, "e04_reasons", cur);
  if (!m.sourceRelpath.empty()) {
    if (!deriveLogicalIdFromSourceRelpath(m.sourceRelpath, &m.logicalId)) {
      cur.err(path + ".source_relpath",
              "cannot derive logical ID (expected a '/Content/' segment and "
              ".mp4 suffix)");
    }
  }
  if (const JsonValue* in = memberObject(obj, path, "input", cur)) {
    m.input = parseStreamInfo(*in, path + ".input", false, cur);
  }
  if (const JsonValue* out = memberObject(obj, path, "output", cur)) {
    m.output = parseStreamInfo(*out, path + ".output", true, cur);
  }
  if (const JsonValue* ver = memberObject(obj, path, "verify", cur)) {
    m.verify = parseVerifyInfo(*ver, path + ".verify", cur);
  }
  const JsonValue* args = obj.find("ffmpeg_args");
  if (args == nullptr) {
    cur.err(path, "missing required field 'ffmpeg_args'");
  } else if (args->is_null()) {
    m.hasFfmpegArgs = false;
  } else if (args->is_array()) {
    m.hasFfmpegArgs = true;
    for (size_t i = 0; i < args->array_items.size(); ++i) {
      const JsonValue& item = args->array_items[i];
      if (!item.is_string()) {
        cur.err(path + ".ffmpeg_args[" + std::to_string(i) + "]",
                "must be a string");
        continue;
      }
      m.ffmpegArgs.push_back(item.string_value);
    }
  } else {
    cur.err(path + ".ffmpeg_args", "must be null or an array of strings");
  }
  m.ok = readBoolField(obj, path, "ok", cur);
  m.errors = readStringArrayField(obj, path, "errors", cur);
  return m;
}

PreparedManifest parseManifestDocument(const JsonValue& root,
                                       JsonCursor& cur) {
  PreparedManifest m;
  if (!root.is_object()) {
    cur.err("<root>", "manifest root must be a JSON object");
    return m;
  }
  const std::string rootPath = "<root>";
  m.schema = readStringField(root, rootPath, "schema", cur);
  m.task = readStringField(root, rootPath, "task", cur);
  m.generatedUtc = readStringField(root, rootPath, "generated_utc", cur);
  m.generator = readStringField(root, rootPath, "generator", cur);
  m.policy = readStringField(root, rootPath, "policy", cur);

  if (const JsonValue* sm =
          memberObject(root, rootPath, "source_manifest", cur)) {
    const std::string p = "source_manifest";
    m.sourceManifest.schema = readStringField(*sm, p, "schema", cur);
    m.sourceManifest.path = readStringField(*sm, p, "path", cur);
    m.sourceManifest.sha256 = readStringField(*sm, p, "sha256", cur);
    m.sourceManifest.videos = readUint32Field(*sm, p, "videos", cur);
  }

  if (const JsonValue* out = memberObject(root, rootPath, "output", cur)) {
    const std::string p = "output";
    m.output.outDir = readStringField(*out, p, "out_dir", cur);
    m.output.moviesSubdir = readStringField(*out, p, "movies_subdir", cur);
    m.output.namePattern = readStringField(*out, p, "name_pattern", cur);
    m.output.app0Prefix = readStringField(*out, p, "app0_prefix", cur);
    m.output.indexRange = readStringField(*out, p, "index_range", cur);
    m.output.payloadCommitted =
        readBoolField(*out, p, "payload_committed", cur);
  }

  if (const JsonValue* sum = memberObject(root, rootPath, "summary", cur)) {
    const std::string p = "summary";
    PreparedManifestSummary& s = m.summary;
    s.inputs = readUint32Field(*sum, p, "inputs", cur);
    s.outputs = readUint32Field(*sum, p, "outputs", cur);
    s.passed = readUint32Field(*sum, p, "passed", cur);
    s.failed = readUint32Field(*sum, p, "failed", cur);
    s.escalated = readUint32Field(*sum, p, "escalated", cur);
    s.inputAudioTracks = readUint32Field(*sum, p, "input_audio_tracks", cur);
    s.inputBytes = readUint64Field(*sum, p, "input_bytes", cur);
    s.outputBytes = readUint64Field(*sum, p, "output_bytes", cur);
    s.outputRatio = readNumberField(*sum, p, "output_ratio", cur);
    s.inputDurationSeconds =
        readNumberField(*sum, p, "input_duration_seconds", cur);
    s.outputDurationSeconds =
        readNumberField(*sum, p, "output_duration_seconds", cur);
    s.actions = readCountMapField(*sum, p, "actions", cur);
    s.outputResolutions =
        readCountMapField(*sum, p, "output_resolutions", cur);
    s.outputVideoProfiles =
        readCountMapField(*sum, p, "output_video_profiles", cur);
    s.checks = readCountMapField(*sum, p, "checks", cur);
    s.packDigestSha256 = readStringField(*sum, p, "pack_digest_sha256", cur);
    s.packDigestRecipe = readStringField(*sum, p, "pack_digest_recipe", cur);
    s.wallSeconds = readNumberField(*sum, p, "wall_seconds", cur);
  }

  const JsonValue* videos = root.find("videos");
  if (videos == nullptr) {
    cur.err(rootPath, "missing required array 'videos'");
  } else if (!videos->is_array()) {
    cur.err("<root>.videos", "must be an array");
  } else {
    m.videos.reserve(videos->array_items.size());
    for (size_t i = 0; i < videos->array_items.size(); ++i) {
      const JsonValue& item = videos->array_items[i];
      const std::string p = "videos[" + std::to_string(i) + "]";
      if (!item.is_object()) {
        cur.err(p, "must be an object");
        PreparedMovieInfo placeholder;
        placeholder.index = static_cast<uint32_t>(i);
        m.videos.push_back(placeholder);
        continue;
      }
      m.videos.push_back(parseMovieInfo(item, p, cur));
    }
  }
  return m;
}

// ---------------------------------------------------------------------------
// Validation
// ---------------------------------------------------------------------------
class ManifestValidator {
 public:
  ManifestValidator(const PreparedManifestValidationOptions& options,
                    ManifestValidationReport* report)
      : options_(options), report_(report) {
    // Keep zero-valued check counters present so compact manifests (e.g. no
    // transcode entries -> no_ctts_ok=0) compare equal to their summary.
    derivedChecks_["probe_ok"] = 0;
    derivedChecks_["decode_ok"] = 0;
    derivedChecks_["faststart_ok"] = 0;
    derivedChecks_["frames_ok"] = 0;
    derivedChecks_["fps_ok"] = 0;
    derivedChecks_["duration_ok"] = 0;
    derivedChecks_["audio_ok"] = 0;
    derivedChecks_["no_ctts_ok"] = 0;
  }

  void error(const std::string& message) {
    ++report_->totalErrors;
    if (report_->errors.size() <
        ManifestValidationReport::kMaxReportedErrors) {
      report_->errors.push_back(message);
    }
  }

  void validateSha256(const std::string& sha, const std::string& path) {
    if (!isLowerHexSha256(sha)) {
      error(path + ": must be 64 lowercase hex characters");
    }
  }

  void validateStream(const PreparedStreamInfo& s, const std::string& path,
                      bool isOutput) {
    if (s.bytes == 0) {
      error(path + ".bytes: must be > 0");
    }
    validateSha256(s.sha256, path + ".sha256");
    if (s.width == 0 || s.height == 0) {
      error(path + ".width/height: must be > 0");
    }
    if (s.width > 16384 || s.height > 16384) {
      error(path + ".width/height: exceeds maximum supported texture size");
    }
    if (s.videoCodec != "h264") {
      error(path + ".video_codec: expected 'h264' (got '" + s.videoCodec +
            "')");
    }
    if (s.profile.empty()) {
      error(path + ".profile: must not be empty");
    }
    if (s.level == 0) {
      error(path + ".level: must be > 0");
    }
    if (s.pixFmt != "yuv420p") {
      error(path + ".pix_fmt: expected 'yuv420p' (got '" + s.pixFmt + "')");
    }
    if (s.fpsNumerator == 0 || s.fpsDenominator == 0) {
      error(path + ".fps: numerator and denominator must be > 0");
    } else {
      const double expectedFps = static_cast<double>(s.fpsNumerator) /
                                 static_cast<double>(s.fpsDenominator);
      if (!(s.fps > 0.0) || !std::isfinite(s.fps) ||
          std::fabs(s.fps - expectedFps) >
              1e-9 * std::max(1.0, expectedFps)) {
        error(path + ".fps: value " + formatDouble(s.fps) +
              " does not match rational '" + s.fpsRational + "'");
      }
    }
    if (s.nbFrames == 0) {
      error(path + ".nb_frames: must be > 0");
    }
    if (!(s.durationSeconds > 0.0) || !std::isfinite(s.durationSeconds)) {
      error(path + ".duration: must be finite and > 0");
    }
    if (s.fpsNumerator > 0 && s.fpsDenominator > 0 && s.nbFrames > 0 &&
        s.durationSeconds > 0.0 && std::isfinite(s.durationSeconds)) {
      const double expectedDuration =
          static_cast<double>(s.nbFrames) *
          static_cast<double>(s.fpsDenominator) /
          static_cast<double>(s.fpsNumerator);
      const double tolerance = std::max(1e-4, expectedDuration * 1e-4);
      if (std::fabs(s.durationSeconds - expectedDuration) > tolerance) {
        error(path + ".duration: " + formatDouble(s.durationSeconds) +
              " inconsistent with nb_frames/fps " +
              formatDouble(expectedDuration) + " (tolerance " +
              formatDouble(tolerance) + ")");
      }
    }
    if (s.videoBitRate == 0) {
      error(path + ".video_bit_rate: must be > 0");
    }

    if (isOutput) {
      if (!s.faststart) {
        error(path +
              ".faststart: output must be faststart (moov before mdat)");
      }
      if (s.syncSamples == 0) {
        error(path + ".sync_samples: must be > 0");
      }
      if (s.topLevelBoxes.empty()) {
        error(path + ".top_level_boxes: must not be empty");
      } else {
        size_t moov = std::numeric_limits<size_t>::max();
        size_t mdat = std::numeric_limits<size_t>::max();
        bool hasFtyp = false;
        for (size_t i = 0; i < s.topLevelBoxes.size(); ++i) {
          const std::string& box = s.topLevelBoxes[i];
          if (box.empty()) {
            error(path + ".top_level_boxes[" + std::to_string(i) +
                  "]: must not be empty");
          }
          if (box == "ftyp") {
            hasFtyp = true;
          } else if (box == "moov" && moov == std::numeric_limits<size_t>::max()) {
            moov = i;
          } else if (box == "mdat" && mdat == std::numeric_limits<size_t>::max()) {
            mdat = i;
          }
        }
        if (!hasFtyp) {
          error(path + ".top_level_boxes: missing 'ftyp'");
        }
        if (moov == std::numeric_limits<size_t>::max()) {
          error(path + ".top_level_boxes: missing 'moov'");
        }
        if (mdat == std::numeric_limits<size_t>::max()) {
          error(path + ".top_level_boxes: missing 'mdat'");
        }
        if (moov != std::numeric_limits<size_t>::max() &&
            mdat != std::numeric_limits<size_t>::max() && moov > mdat) {
          error(path +
                ".top_level_boxes: 'moov' must appear before 'mdat' for "
                "faststart");
        }
      }
      if (s.width > 1920 || s.height > 1080) {
        error(path + ".width/height: exceeds PS4 H.264 decoder limit 1920x1080");
      }
      if (s.level > 42) {
        error(path + ".level: exceeds PS4 H.264 level 4.2 (" +
              std::to_string(s.level) + ")");
      }
    }

    if (s.hasAudio) {
      if (s.audioCodec != "aac") {
        error(path + ".audio_codec: expected 'aac' (got '" + s.audioCodec +
              "')");
      }
      if (s.audioProfile != "LC") {
        error(path + ".audio_profile: expected 'LC' (got '" + s.audioProfile +
              "')");
      }
      if (s.audioSampleRate != 48000) {
        error(path + ".audio_sample_rate: expected 48000 (got " +
              std::to_string(s.audioSampleRate) + ")");
      }
      if (s.audioChannels != 2) {
        error(path + ".audio_channels: expected 2 stereo channels (got " +
              std::to_string(s.audioChannels) + ")");
      }
      if (!(s.audioDurationSeconds > 0.0) ||
          !std::isfinite(s.audioDurationSeconds)) {
        error(path + ".audio_duration: must be finite and > 0");
      }
      if (s.audioBitRate == 0) {
        error(path + ".audio_bit_rate: must be > 0");
      }
    } else if (!s.audioCodec.empty() || !s.audioProfile.empty() ||
               s.audioSampleRate != 0 || s.audioChannels != 0 ||
               s.audioDurationSeconds != 0.0 || s.audioBitRate != 0) {
      error(path +
            ": audio_* fields must be empty/zero when has_audio is false");
    }
  }

  void validateMovie(const PreparedMovieInfo& m,
                     const PreparedManifestOutput& output, size_t position,
                     bool patternValid, const std::string& expectedName) {
    const std::string p = "videos[" + std::to_string(position) + "]";
    if (m.index != static_cast<uint32_t>(position)) {
      error(p + ".index: expected " + std::to_string(position) + " (got " +
            std::to_string(m.index) +
            "); indices must be contiguous 0..N-1 in ascending order");
    }

    static const char* const kCategories[] = {"Event", "Fam", "Logo",
                                              "Player"};
    bool categoryKnown = false;
    for (const char* category : kCategories) {
      if (m.category == category) {
        categoryKnown = true;
        break;
      }
    }
    if (!categoryKnown) {
      error(p + ".category: unsupported category '" + m.category +
            "' (expected Event/Fam/Logo/Player)");
    }
    if (!m.category.empty()) {
      ++report_->categoryCounts[m.category];
    }

    if (m.filename.empty()) {
      error(p + ".filename: must not be empty");
    } else {
      if (m.filename.find('/') != std::string::npos ||
          m.filename.find('\\') != std::string::npos) {
        error(p + ".filename: must be a bare filename");
      }
      if (!endsWithCaseInsensitive(m.filename, ".mp4")) {
        error(p + ".filename: must end with '.mp4' (got '" + m.filename + "')");
      }
      const std::string lowerName = toLowerAscii(m.filename);
      if (!seenFilenamesLower_.insert(lowerName).second) {
        error(p + ".filename: duplicate filename '" + m.filename + "'");
      }
    }

    if (m.sourceRelpath.empty()) {
      error(p + ".source_relpath: must not be empty");
    } else {
      std::string derived;
      if (!deriveLogicalIdFromSourceRelpath(m.sourceRelpath, &derived)) {
        error(p + ".source_relpath: cannot derive /Game logical ID (expected "
              "a '/Content/' segment and .mp4 suffix)");
      } else if (m.logicalId != derived) {
        error(p + ".logical_id: expected '" + derived +
              "' derived from source_relpath (got '" + m.logicalId + "')");
      }
      const size_t slash = m.sourceRelpath.rfind('/');
      const std::string base = slash == std::string::npos
                                   ? m.sourceRelpath
                                   : m.sourceRelpath.substr(slash + 1);
      if (base != m.filename) {
        error(p + ".source_relpath: basename '" + base +
              "' must equal filename '" + m.filename + "'");
      }
      if (!m.category.empty()) {
        const std::string marker = "/Bacchus/Movie/" + m.category + "/";
        if (m.sourceRelpath.find(marker) == std::string::npos) {
          error(p + ".source_relpath: expected '/Bacchus/Movie/" +
                m.category + "/' segment");
        }
      }
      if (!seenSourceRelpaths_.insert(m.sourceRelpath).second) {
        error(p + ".source_relpath: duplicate source_relpath '" +
              m.sourceRelpath + "'");
      }
    }

    if (m.logicalId.empty()) {
      error(p + ".logical_id: must not be empty");
    } else {
      if (m.logicalId.rfind("/Game/", 0) != 0) {
        error(p + ".logical_id: expected a '/Game/...' path (got '" +
              m.logicalId + "')");
      }
      if (!seenLogicalIds_.insert(m.logicalId).second) {
        error(p + ".logical_id: duplicate logical ID '" + m.logicalId + "'");
      }
    }

    if (m.outputRelpath.empty()) {
      error(p + ".output_relpath: must not be empty");
    } else {
      if (!seenOutputRelpaths_.insert(m.outputRelpath).second) {
        error(p + ".output_relpath: duplicate output_relpath '" +
              m.outputRelpath + "'");
      }
      if (patternValid) {
        const std::string expectedRel =
            output.moviesSubdir + "/" + expectedName;
        if (m.outputRelpath != expectedRel) {
          error(p + ".output_relpath: expected '" + expectedRel +
                "' (got '" + m.outputRelpath + "')");
        }
      }
      if (m.outputRelpath.front() == '/' ||
          m.outputRelpath.find('\\') != std::string::npos ||
          m.outputRelpath.find("..") != std::string::npos) {
        error(p + ".output_relpath: must be a safe relative '/' path (got '" +
              m.outputRelpath + "')");
      }
    }

    if (m.app0Path.empty()) {
      error(p + ".app0_path: must not be empty");
    } else {
      if (!seenApp0Paths_.insert(m.app0Path).second) {
        error(p + ".app0_path: duplicate app0_path '" + m.app0Path + "'");
      }
      if (patternValid) {
        const std::string expectedApp0 =
            output.app0Prefix + "/" + expectedName;
        if (m.app0Path != expectedApp0) {
          error(p + ".app0_path: expected '" + expectedApp0 + "' (got '" +
                m.app0Path + "')");
        }
      }
    }

    if (m.e04Action.empty()) {
      error(p + ".e04_action: must not be empty");
    }
    const bool actionCopy = m.action == "copy";
    const bool actionRemux = m.action == "remux_faststart";
    const bool actionTranscode = m.action == "transcode";
    if (!actionCopy && !actionRemux && !actionTranscode) {
      error(p + ".action: unsupported action '" + m.action +
            "' (expected copy/remux_faststart/transcode)");
    } else if (actionCopy) {
      ++report_->copyCount;
    } else if (actionRemux) {
      ++report_->remuxFaststartCount;
    } else {
      ++report_->transcodeCount;
    }
    if (!m.action.empty()) {
      ++report_->actionCounts[m.action];
    }
    if (actionCopy && m.hasFfmpegArgs) {
      error(p + ".ffmpeg_args: copy entries must have null ffmpeg_args");
    }
    if ((actionRemux || actionTranscode) &&
        (!m.hasFfmpegArgs || m.ffmpegArgs.empty())) {
      error(p + ".ffmpeg_args: " + m.action +
            " entries must list ffmpeg arguments");
    }

    if (!m.ok) {
      error(p + ".ok: must be true");
    }
    if (!m.errors.empty()) {
      error(p + ".errors: must be empty (got " +
            std::to_string(m.errors.size()) + " error(s))");
    }

    validateStream(m.input, p + ".input", false);
    validateStream(m.output, p + ".output", true);

    if (m.input.nbFrames != m.output.nbFrames) {
      error(p + ": input/output nb_frames mismatch (" +
            std::to_string(m.input.nbFrames) + " vs " +
            std::to_string(m.output.nbFrames) + ")");
    }
    if (m.input.hasAudio != m.output.hasAudio) {
      error(p + ": input/output has_audio mismatch");
    }
    if (m.input.fpsNumerator != m.output.fpsNumerator ||
        m.input.fpsDenominator != m.output.fpsDenominator) {
      error(p + ": input/output fps rational mismatch ('" +
            m.input.fpsRational + "' vs '" + m.output.fpsRational + "')");
    }
    if (std::isfinite(m.input.durationSeconds) &&
        std::isfinite(m.output.durationSeconds) && m.input.durationSeconds > 0 &&
        m.output.durationSeconds > 0) {
      const double durationDiff = std::fabs(m.input.durationSeconds -
                                            m.output.durationSeconds);
      const double tolerance =
          std::max(0.002, 0.001 * m.input.durationSeconds);
      if (durationDiff > tolerance) {
        error(p + ": input/output duration mismatch " +
              formatDouble(durationDiff) + " s exceeds " +
              formatDouble(tolerance) + " s");
      }
    }
    if (actionCopy) {
      if (m.input.sha256 != m.output.sha256 ||
          m.input.bytes != m.output.bytes) {
        error(p + ": copy action requires byte-identical input/output "
              "(sha256 and bytes must match)");
      }
    } else if (actionRemux || actionTranscode) {
      if (m.input.sha256 == m.output.sha256) {
        error(p + ": " + m.action +
              " output sha256 must differ from input sha256");
      }
    }
    if (!m.output.sha256.empty() &&
        !seenOutputSha256_.insert(m.output.sha256).second) {
      error(p + ".output.sha256: duplicate output sha256 '" +
            m.output.sha256 + "'");
    }

    const PreparedVerifyInfo& v = m.verify;
    if (v.probe) {
      ++derivedChecks_["probe_ok"];
    }
    if (v.decode) {
      ++derivedChecks_["decode_ok"];
    }
    if (v.faststart) {
      ++derivedChecks_["faststart_ok"];
    }
    if (v.frames) {
      ++derivedChecks_["frames_ok"];
    }
    if (v.fps) {
      ++derivedChecks_["fps_ok"];
    }
    if (v.duration) {
      ++derivedChecks_["duration_ok"];
    }
    if (v.audio) {
      ++derivedChecks_["audio_ok"];
    }
    if (v.noCtts == 1) {
      ++derivedChecks_["no_ctts_ok"];
    }
    if (options_.requireAllVerified) {
      if (!v.probe) {
        error(p + ".verify.probe: must be true");
      }
      if (!v.decode) {
        error(p + ".verify.decode: must be true");
      }
      if (!v.faststart) {
        error(p + ".verify.faststart: must be true");
      }
      if (!v.frames) {
        error(p + ".verify.frames: must be true");
      }
      if (!v.fps) {
        error(p + ".verify.fps: must be true");
      }
      if (!v.duration) {
        error(p + ".verify.duration: must be true");
      }
      if (!v.audio) {
        error(p + ".verify.audio: must be true");
      }
    }
    if (!v.hasNoCttsField) {
      error(p + ".verify.no_ctts: field is required (boolean or null)");
    } else {
      if (v.noCtts < -1 || v.noCtts > 1) {
        error(p + ".verify.no_ctts: invalid value");
      }
      if (actionTranscode) {
        if (v.noCtts != 1) {
          error(p + ".verify.no_ctts: transcode entries must verify "
                "no_ctts=true");
        }
        if (m.output.hasCtts) {
          error(p + ".output.has_ctts: transcode output must not contain ctts");
        }
      } else {
        if (v.noCtts == 1 && m.output.hasCtts) {
          error(p +
                ": verify.no_ctts=true contradicts output.has_ctts=true");
        }
        if (v.noCtts == 0 && !m.output.hasCtts) {
          error(p +
                ": verify.no_ctts=false contradicts output.has_ctts=false");
        }
      }
    }
    if (!v.decodeErrors.empty()) {
      error(p + ".verify.decode_errors: must be empty (got " +
            std::to_string(v.decodeErrors.size()) + " error(s))");
    }
    if (!v.errors.empty()) {
      error(p + ".verify.errors: must be empty (got " +
            std::to_string(v.errors.size()) + " error(s))");
    }
    if (!std::isfinite(v.durationDeltaMs) || v.durationDeltaMs < 0.0) {
      error(p + ".verify.duration_delta_ms: must be finite and >= 0");
    } else {
      if (v.durationDeltaMs > 50.0) {
        error(p + ".verify.duration_delta_ms: exceeds 50 ms tolerance (" +
              formatDouble(v.durationDeltaMs) + " ms)");
      }
      if (std::isfinite(m.input.durationSeconds) &&
          std::isfinite(m.output.durationSeconds)) {
        const double expectedDelta =
            std::fabs(m.input.durationSeconds - m.output.durationSeconds) *
            1000.0;
        if (std::fabs(v.durationDeltaMs - expectedDelta) > 0.01) {
          error(p + ".verify.duration_delta_ms: " +
                formatDouble(v.durationDeltaMs) +
                " inconsistent with |input.duration - output.duration|*1000 = " +
                formatDouble(expectedDelta));
        }
      }
    }

    // Aggregate totals / distributions for summary cross-checks.
    if (m.input.hasAudio) {
      ++inputAudioTracks_;
    }
    totalInputBytes_ += m.input.bytes;
    totalOutputBytes_ += m.output.bytes;
    if (std::isfinite(m.input.durationSeconds)) {
      totalInputDurationSeconds_ += m.input.durationSeconds;
    }
    if (std::isfinite(m.output.durationSeconds)) {
      totalOutputDurationSeconds_ += m.output.durationSeconds;
    }
    if (!m.output.profile.empty() && m.output.level > 0) {
      ++derivedProfiles_[formatProfileLevel(m.output.profile, m.output.level)];
    }
    if (m.output.width > 0 && m.output.height > 0) {
      ++report_->resolutionCounts[resolutionKey(m.output.width, m.output.height)];
    }
    if (!m.action.empty()) {
      ++derivedActions_[m.action];
    }
  }

  size_t inputAudioTracks() const { return inputAudioTracks_; }
  uint64_t totalInputBytes() const { return totalInputBytes_; }
  uint64_t totalOutputBytes() const { return totalOutputBytes_; }
  double totalInputDurationSeconds() const { return totalInputDurationSeconds_; }
  double totalOutputDurationSeconds() const { return totalOutputDurationSeconds_; }
  const std::map<std::string, uint32_t>& derivedChecks() const {
    return derivedChecks_;
  }
  const std::map<std::string, uint32_t>& derivedActions() const {
    return derivedActions_;
  }
  const std::map<std::string, uint32_t>& derivedProfiles() const {
    return derivedProfiles_;
  }

 private:
  const PreparedManifestValidationOptions& options_;
  ManifestValidationReport* report_;
  std::set<std::string> seenFilenamesLower_;
  std::set<std::string> seenLogicalIds_;
  std::set<std::string> seenSourceRelpaths_;
  std::set<std::string> seenOutputRelpaths_;
  std::set<std::string> seenApp0Paths_;
  std::set<std::string> seenOutputSha256_;
  std::map<std::string, uint32_t> derivedChecks_;
  std::map<std::string, uint32_t> derivedActions_;
  std::map<std::string, uint32_t> derivedProfiles_;
  size_t inputAudioTracks_ = 0;
  uint64_t totalInputBytes_ = 0;
  uint64_t totalOutputBytes_ = 0;
  double totalInputDurationSeconds_ = 0.0;
  double totalOutputDurationSeconds_ = 0.0;
};

bool isSafeSingleComponent(std::string_view text) {
  if (text.empty() || text == "." || text == "..") {
    return false;
  }
  if (text.front() == '/' || text.back() == '/') {
    return false;
  }
  return text.find('/') == std::string_view::npos &&
         text.find('\\') == std::string_view::npos &&
         text.find("..") == std::string_view::npos;
}

std::string formatCountMap(const std::map<std::string, uint32_t>& counts) {
  std::ostringstream out;
  bool first = true;
  for (const auto& entry : counts) {
    if (!first) {
      out << ", ";
    }
    first = false;
    out << entry.first << "=" << entry.second;
  }
  return out.str();
}

}  // namespace

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------
bool computePreparedPackDigest(const PreparedManifest& manifest,
                               std::string* outHex, std::string* error) {
  if (outHex == nullptr) {
    setError(error, "computePreparedPackDigest: output is null");
    return false;
  }
  if (manifest.videos.empty()) {
    setError(error, "computePreparedPackDigest: manifest has no videos");
    return false;
  }
  Sha256 hash;
  for (const PreparedMovieInfo& m : manifest.videos) {
    const std::string line = std::to_string(m.index) + "\t" + m.action + "\t" +
                             m.input.sha256 + "\t" + m.output.sha256 + "\t" +
                             std::to_string(m.output.bytes) + "\n";
    hash.update(line);
  }
  *outHex = hash.finalHex();
  return true;
}

bool validatePreparedMovieManifest(const PreparedManifest& manifest,
                                   const PreparedManifestValidationOptions& options,
                                   ManifestValidationReport* report,
                                   std::string* error) {
  ManifestValidationReport local;
  if (report == nullptr) {
    report = &local;
  }
  *report = ManifestValidationReport{};
  ManifestValidator validator(options, report);

  if (manifest.schema != kPreparedMoviesSchema) {
    validator.error("schema: expected '" + std::string(kPreparedMoviesSchema) +
                    "' (got '" + manifest.schema + "')");
  }
  if (manifest.task.empty()) {
    validator.error("task: must not be empty");
  }
  if (manifest.generator.empty()) {
    validator.error("generator: must not be empty");
  }
  if (manifest.policy.empty()) {
    validator.error("policy: must not be empty");
  }
  if (manifest.generatedUtc.empty()) {
    validator.error("generated_utc: must not be empty");
  }

  if (manifest.sourceManifest.schema.empty()) {
    validator.error("source_manifest.schema: must not be empty");
  }
  if (manifest.sourceManifest.path.empty()) {
    validator.error("source_manifest.path: must not be empty");
  }
  validator.validateSha256(manifest.sourceManifest.sha256,
                           "source_manifest.sha256");
  const size_t videoCount = manifest.videos.size();
  if (options.expectedVideoCount > 0 &&
      videoCount != options.expectedVideoCount) {
    validator.error("videos: expected " +
                    std::to_string(options.expectedVideoCount) +
                    " entries (got " + std::to_string(videoCount) + ")");
  }
  if (videoCount == 0) {
    validator.error("videos: manifest contains no movies");
  }
  if (manifest.sourceManifest.videos != videoCount) {
    validator.error("source_manifest.videos: expected " +
                    std::to_string(videoCount) + " (got " +
                    std::to_string(manifest.sourceManifest.videos) + ")");
  }

  // Output block.
  if (manifest.output.outDir.empty()) {
    validator.error("output.out_dir: must not be empty");
  }
  if (!isSafeSingleComponent(manifest.output.moviesSubdir)) {
    validator.error("output.movies_subdir: must be a single safe path "
                    "component (got '" +
                    manifest.output.moviesSubdir + "')");
  }
  bool patternValid = false;
  std::string patternProbe;
  if (manifest.output.namePattern.empty()) {
    validator.error("output.name_pattern: must not be empty");
  } else if (manifest.output.namePattern.find('/') != std::string::npos ||
             manifest.output.namePattern.find('\\') != std::string::npos ||
             manifest.output.namePattern.find("..") != std::string::npos) {
    validator.error("output.name_pattern: must be a bare filename pattern "
                    "(got '" +
                    manifest.output.namePattern + "')");
  } else {
    std::string patternError;
    if (!formatNamePattern(manifest.output.namePattern, 0, &patternProbe,
                           &patternError)) {
      validator.error("output.name_pattern: " + patternError);
    } else {
      patternValid = true;
    }
  }
  if (manifest.output.app0Prefix.empty()) {
    validator.error("output.app0_prefix: must not be empty");
  } else {
    if (manifest.output.app0Prefix.front() != '/') {
      validator.error("output.app0_prefix: must start with '/' (got '" +
                      manifest.output.app0Prefix + "')");
    }
    if (manifest.output.app0Prefix.back() == '/') {
      validator.error("output.app0_prefix: must not end with '/' (got '" +
                      manifest.output.app0Prefix + "')");
    }
    if (manifest.output.app0Prefix.find("..") != std::string::npos ||
        manifest.output.app0Prefix.find('\\') != std::string::npos) {
      validator.error("output.app0_prefix: must be a clean '/' package path "
                      "(got '" +
                      manifest.output.app0Prefix + "')");
    }
  }
  if (!manifest.output.moviesSubdir.empty() &&
      !manifest.output.app0Prefix.empty() &&
      manifest.output.app0Prefix != "/app0/" + manifest.output.moviesSubdir) {
    validator.error("output.app0_prefix: expected '/app0/" +
                    manifest.output.moviesSubdir + "' (got '" +
                    manifest.output.app0Prefix + "')");
  }
  if (manifest.output.indexRange.empty()) {
    validator.error("output.index_range: must not be empty");
  } else if (videoCount > 0 && videoCount <= 1000000u) {
    const std::string expectedRange =
        zeroPad2(0) + ".." + zeroPad2(static_cast<uint32_t>(videoCount - 1));
    if (manifest.output.indexRange != expectedRange) {
      validator.error("output.index_range: expected '" + expectedRange +
                      "' (got '" + manifest.output.indexRange + "')");
    }
  }
  if (manifest.output.payloadCommitted) {
    validator.error("output.payload_committed: must be false (original or "
                    "converted movie payloads must never be committed)");
  }

  // Per-video validation.
  for (size_t i = 0; i < videoCount; ++i) {
    std::string expectedName;
    if (patternValid) {
      std::string ignoredError;
      (void)formatNamePattern(manifest.output.namePattern,
                              manifest.videos[i].index, &expectedName,
                              &ignoredError);
    }
    validator.validateMovie(manifest.videos[i], manifest.output, i,
                            patternValid, expectedName);
  }

  // Summary cross-checks.
  const PreparedManifestSummary& summary = manifest.summary;
  if (summary.inputs != videoCount) {
    validator.error("summary.inputs: expected " + std::to_string(videoCount) +
                    " (got " + std::to_string(summary.inputs) + ")");
  }
  if (summary.outputs != videoCount) {
    validator.error("summary.outputs: expected " + std::to_string(videoCount) +
                    " (got " + std::to_string(summary.outputs) + ")");
  }
  if (summary.passed != videoCount) {
    validator.error("summary.passed: expected " + std::to_string(videoCount) +
                    " (got " + std::to_string(summary.passed) + ")");
  }
  if (summary.failed != 0) {
    validator.error("summary.failed: must be 0 (got " +
                    std::to_string(summary.failed) + ")");
  }
  if (summary.escalated != 0) {
    validator.error("summary.escalated: must be 0 (got " +
                    std::to_string(summary.escalated) + ")");
  }
  if (summary.inputAudioTracks != validator.inputAudioTracks()) {
    validator.error("summary.input_audio_tracks: expected " +
                    std::to_string(validator.inputAudioTracks()) + " (got " +
                    std::to_string(summary.inputAudioTracks) + ")");
  }
  if (summary.inputBytes != validator.totalInputBytes()) {
    validator.error("summary.input_bytes: expected " +
                    std::to_string(validator.totalInputBytes()) + " (got " +
                    std::to_string(summary.inputBytes) + ")");
  }
  if (summary.outputBytes != validator.totalOutputBytes()) {
    validator.error("summary.output_bytes: expected " +
                    std::to_string(validator.totalOutputBytes()) + " (got " +
                    std::to_string(summary.outputBytes) + ")");
  }
  if (validator.totalInputBytes() > 0) {
    const double expectedRatio =
        static_cast<double>(validator.totalOutputBytes()) /
        static_cast<double>(validator.totalInputBytes());
    if (!std::isfinite(summary.outputRatio) ||
        std::fabs(summary.outputRatio - expectedRatio) > 1e-4) {
      validator.error("summary.output_ratio: expected " +
                      formatDouble(expectedRatio) + " (got " +
                      formatDouble(summary.outputRatio) + ")");
    }
  }
  if (!std::isfinite(summary.inputDurationSeconds) ||
      std::fabs(summary.inputDurationSeconds -
                validator.totalInputDurationSeconds()) > 1e-3) {
    validator.error("summary.input_duration_seconds: expected " +
                    formatDouble(validator.totalInputDurationSeconds()) +
                    " (got " +
                    formatDouble(summary.inputDurationSeconds) + ")");
  }
  if (!std::isfinite(summary.outputDurationSeconds) ||
      std::fabs(summary.outputDurationSeconds -
                validator.totalOutputDurationSeconds()) > 1e-3) {
    validator.error("summary.output_duration_seconds: expected " +
                    formatDouble(validator.totalOutputDurationSeconds()) +
                    " (got " +
                    formatDouble(summary.outputDurationSeconds) + ")");
  }
  if (summary.actions != validator.derivedActions()) {
    validator.error("summary.actions: expected {" +
                    formatCountMap(validator.derivedActions()) +
                    "} (got {" + formatCountMap(summary.actions) + "})");
  }
  std::map<std::string, uint32_t> expectedResolutions;
  for (const auto& entry : report->resolutionCounts) {
    expectedResolutions[entry.first] = static_cast<uint32_t>(entry.second);
  }
  if (summary.outputResolutions != expectedResolutions) {
    validator.error("summary.output_resolutions: expected {" +
                    formatCountMap(expectedResolutions) + "} (got {" +
                    formatCountMap(summary.outputResolutions) + "})");
  }
  if (summary.outputVideoProfiles != validator.derivedProfiles()) {
    validator.error("summary.output_video_profiles: expected {" +
                    formatCountMap(validator.derivedProfiles()) +
                    "} (got {" +
                    formatCountMap(summary.outputVideoProfiles) + "})");
  }
  if (summary.checks != validator.derivedChecks()) {
    validator.error("summary.checks: expected {" +
                    formatCountMap(validator.derivedChecks()) + "} (got {" +
                    formatCountMap(summary.checks) + "})");
  }
  if (summary.packDigestRecipe.empty()) {
    validator.error("summary.pack_digest_recipe: must not be empty");
  }
  validator.validateSha256(summary.packDigestSha256,
                           "summary.pack_digest_sha256");
  if (!std::isfinite(summary.wallSeconds) || summary.wallSeconds < 0.0) {
    validator.error("summary.wall_seconds: must be finite and >= 0");
  }

  report->videosChecked = videoCount;
  report->audioTrackCount = validator.inputAudioTracks();
  report->totalInputBytes = validator.totalInputBytes();
  report->totalOutputBytes = validator.totalOutputBytes();
  report->totalInputDurationSeconds =
      validator.totalInputDurationSeconds();
  report->totalOutputDurationSeconds =
      validator.totalOutputDurationSeconds();
  report->declaredPackDigest = summary.packDigestSha256;
  if (options.computePackDigest) {
    report->packDigestChecked = true;
    std::string computed;
    std::string digestError;
    if (!computePreparedPackDigest(manifest, &computed, &digestError)) {
      validator.error("pack digest: " + digestError);
    } else {
      report->computedPackDigest = computed;
      report->packDigestMatched = computed == summary.packDigestSha256;
      if (computed != summary.packDigestSha256) {
        validator.error("summary.pack_digest_sha256 mismatch: declared '" +
                        summary.packDigestSha256 + "', computed '" +
                        computed + "'");
      }
    }
  }

  report->ok = report->totalErrors == 0;
  if (!report->ok) {
    setError(error,
             "prepared movie manifest validation failed (" +
                 std::to_string(report->totalErrors) + " error(s)); first: " +
                 (report->errors.empty() ? std::string("unknown")
                                         : report->errors.front()));
    return false;
  }
  return true;
}

bool parsePreparedMovieManifest(const std::string& jsonText,
                                const std::string& sourceName,
                                PreparedManifest* out,
                                ManifestValidationReport* report,
                                const PreparedManifestValidationOptions& options,
                                std::string* error) {
  if (out == nullptr || report == nullptr) {
    setError(error, "parsePreparedMovieManifest: output/report is null");
    return false;
  }
  *out = PreparedManifest{};
  *report = ManifestValidationReport{};
  report->manifestBytes = jsonText.size();
  report->manifestSha256 = sha256Hex(jsonText);

  const std::string label =
      sourceName.empty() ? std::string("<manifest>") : sourceName;
  JsonValue root;
  try {
    root = parse_json(jsonText, label);
  } catch (const JsonParseError& e) {
    const std::string message = "JSON parse error in " + label + " at line " +
                                std::to_string(e.line()) + ", column " +
                                std::to_string(e.column()) + ": " +
                                e.what();
    report->errors.push_back(message);
    report->totalErrors = 1;
    report->ok = false;
    setError(error, message);
    return false;
  }

  std::vector<std::string> parseErrors;
  JsonCursor cursor;
  cursor.errors = &parseErrors;
  *out = parseManifestDocument(root, cursor);

  ManifestValidationReport validation;
  (void)validatePreparedMovieManifest(*out, options, &validation, nullptr);
  *report = validation;
  report->manifestBytes = jsonText.size();
  report->manifestSha256 = sha256Hex(jsonText);

  if (!parseErrors.empty()) {
    std::vector<std::string> combined = parseErrors;
    combined.insert(combined.end(), report->errors.begin(),
                    report->errors.end());
    report->totalErrors += parseErrors.size();
    report->ok = false;
    if (combined.size() > ManifestValidationReport::kMaxReportedErrors) {
      combined.resize(ManifestValidationReport::kMaxReportedErrors);
    }
    report->errors = std::move(combined);
  }
  if (!report->ok) {
    std::string message =
        "prepared movie manifest validation failed (" +
        std::to_string(report->totalErrors) + " error(s)); first: " +
        (report->errors.empty() ? std::string("unknown")
                                : report->errors.front());
    if (!parseErrors.empty()) {
      message = "prepared movie manifest parsing/validation failed (" +
                std::to_string(report->totalErrors) + " error(s)); first: " +
                report->errors.front();
    }
    setError(error, message);
    return false;
  }
  return true;
}

bool loadPreparedMovieManifest(const std::string& manifestPath,
                               PreparedManifest* out,
                               ManifestValidationReport* report,
                               const PreparedManifestValidationOptions& options,
                               std::string* error) {
  if (out == nullptr || report == nullptr) {
    setError(error, "loadPreparedMovieManifest: output/report is null");
    return false;
  }
  std::ifstream stream(manifestPath, std::ios::binary);
  if (!stream) {
    *report = ManifestValidationReport{};
    const std::string message =
        "failed to open prepared movie manifest '" + manifestPath + "'";
    report->ok = false;
    report->totalErrors = 1;
    report->errors.push_back(message);
    setError(error, message);
    return false;
  }
  std::ostringstream buffer;
  buffer << stream.rdbuf();
  if (stream.bad()) {
    *report = ManifestValidationReport{};
    const std::string message =
        "failed to read prepared movie manifest '" + manifestPath + "'";
    report->ok = false;
    report->totalErrors = 1;
    report->errors.push_back(message);
    setError(error, message);
    return false;
  }
  return parsePreparedMovieManifest(buffer.str(), manifestPath, out, report,
                                    options, error);
}

std::string formatManifestValidationReport(
    const ManifestValidationReport& report) {
  std::ostringstream out;
  out << "ok=" << (report.ok ? "true" : "false") << "\n";
  out << "total_errors=" << report.totalErrors << "\n";
  out << "videos_checked=" << report.videosChecked << "\n";
  out << "actions: copy=" << report.copyCount
      << " remux_faststart=" << report.remuxFaststartCount
      << " transcode=" << report.transcodeCount << "\n";
  out << "action_counts=";
  {
    bool first = true;
    for (const auto& entry : report.actionCounts) {
      if (!first) {
        out << ",";
      }
      first = false;
      out << entry.first << "=" << entry.second;
    }
  }
  out << "\n";
  out << "categories=";
  {
    bool first = true;
    for (const auto& entry : report.categoryCounts) {
      if (!first) {
        out << ",";
      }
      first = false;
      out << entry.first << "=" << entry.second;
    }
  }
  out << "\n";
  out << "resolutions=";
  {
    bool first = true;
    for (const auto& entry : report.resolutionCounts) {
      if (!first) {
        out << ",";
      }
      first = false;
      out << entry.first << "=" << entry.second;
    }
  }
  out << "\n";
  out << "audio_tracks=" << report.audioTrackCount << "\n";
  out << "input_bytes=" << report.totalInputBytes << "\n";
  out << "output_bytes=" << report.totalOutputBytes << "\n";
  out << "input_duration_seconds="
      << formatDouble(report.totalInputDurationSeconds) << "\n";
  out << "output_duration_seconds="
      << formatDouble(report.totalOutputDurationSeconds) << "\n";
  out << "manifest_bytes=" << report.manifestBytes << "\n";
  out << "manifest_sha256=" << report.manifestSha256 << "\n";
  out << "pack_digest_checked="
      << (report.packDigestChecked ? "true" : "false") << "\n";
  out << "pack_digest_matched="
      << (report.packDigestMatched ? "true" : "false") << "\n";
  out << "declared_pack_digest=" << report.declaredPackDigest << "\n";
  out << "computed_pack_digest=" << report.computedPackDigest << "\n";
  for (size_t i = 0; i < report.errors.size(); ++i) {
    out << "error[" << i << "]=" << report.errors[i] << "\n";
  }
  if (report.totalErrors > report.errors.size()) {
    out << "errors_truncated="
        << (report.totalErrors - report.errors.size()) << "\n";
  }
  return out.str();
}

}  // namespace dg::runtime
