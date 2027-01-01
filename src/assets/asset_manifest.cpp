// asset_manifest.cpp - Manifest parsing and validation for the asset registry.
// Mirrors docs/ps4/asset_manifest.schema.json and the semantic checks in
// tools/ps4/validate_asset_manifest.py using only the C++ standard library.
#include "asset_manifest_internal.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <initializer_list>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "manifest_json.h"

namespace dg::assets {

// ---------------------------------------------------------------------------
// Enum names and parsing
// ---------------------------------------------------------------------------

const char* asset_category_name(AssetCategory category) noexcept {
  switch (category) {
    case AssetCategory::Texture: return "texture";
    case AssetCategory::Audio: return "audio";
    case AssetCategory::Video: return "video";
    case AssetCategory::Data: return "data";
    case AssetCategory::Font: return "font";
    case AssetCategory::Shader: return "shader";
    case AssetCategory::Raw: return "raw";
  }
  return "unknown";
}

const char* asset_residency_name(AssetResidency residency) noexcept {
  switch (residency) {
    case AssetResidency::Resident: return "resident";
    case AssetResidency::Preload: return "preload";
    case AssetResidency::OnDemand: return "ondemand";
    case AssetResidency::Stream: return "stream";
  }
  return "unknown";
}

const char* asset_codec_name(AssetCodec codec) noexcept {
  switch (codec) {
    case AssetCodec::None: return "none";
    case AssetCodec::Zlib: return "zlib";
  }
  return "unknown";
}

const char* asset_storage_name(AssetStorage storage) noexcept {
  switch (storage) {
    case AssetStorage::Pack: return "pack";
    case AssetStorage::Loose: return "loose";
  }
  return "unknown";
}

std::optional<AssetCategory> parse_asset_category(std::string_view name) {
  if (name == "texture") return AssetCategory::Texture;
  if (name == "audio") return AssetCategory::Audio;
  if (name == "video") return AssetCategory::Video;
  if (name == "data") return AssetCategory::Data;
  if (name == "font") return AssetCategory::Font;
  if (name == "shader") return AssetCategory::Shader;
  if (name == "raw") return AssetCategory::Raw;
  return std::nullopt;
}

std::optional<AssetResidency> parse_asset_residency(std::string_view name) {
  if (name == "resident") return AssetResidency::Resident;
  if (name == "preload") return AssetResidency::Preload;
  if (name == "ondemand") return AssetResidency::OnDemand;
  if (name == "stream") return AssetResidency::Stream;
  return std::nullopt;
}

std::optional<AssetCodec> parse_asset_codec(std::string_view name) {
  if (name == "none") return AssetCodec::None;
  if (name == "zlib") return AssetCodec::Zlib;
  return std::nullopt;
}

std::optional<AssetStorage> parse_asset_storage(std::string_view name) {
  if (name == "pack") return AssetStorage::Pack;
  if (name == "loose") return AssetStorage::Loose;
  return std::nullopt;
}

std::optional<AssetType> pack_type_for_category(
    AssetCategory category) noexcept {
  switch (category) {
    case AssetCategory::Texture: return AssetType::Texture;
    case AssetCategory::Audio: return AssetType::Audio;
    case AssetCategory::Video: return AssetType::Video;
    case AssetCategory::Data: return AssetType::Data;
    case AssetCategory::Font: return AssetType::Font;
    case AssetCategory::Shader: return AssetType::Other;
    case AssetCategory::Raw: return AssetType::Other;
  }
  return std::nullopt;
}

}  // namespace dg::assets

namespace dg::assets::detail {
namespace {

using Kind = JsonValue::Kind;

constexpr int64_t kI64Max = std::numeric_limits<int64_t>::max();

Status Invalid(const std::string& message) {
  return Status::Error(ErrorCode::ManifestInvalid, message);
}

bool IsReservedDosName(const std::string& stem) {
  static const char* const kReserved[] = {
      "con",  "prn",  "aux",  "nul",  "com1", "com2", "com3",
      "com4", "com5", "com6", "com7", "com8", "com9", "lpt1",
      "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8",
      "lpt9"};
  for (const char* name : kReserved) {
    if (stem == name) return true;
  }
  return false;
}

bool IsLowerAlnum(char c) {
  return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
}

bool IsRelPathChar(char c) {
  return IsLowerAlnum(c) || c == '.' || c == '_' || c == '-';
}

// Returns empty string when `path` satisfies the manifest relpath/idpath rules
// (schema pattern + validator _path_problem), otherwise a description.
std::string RelPathProblem(const std::string& path) {
  if (path.size() > 120) return "path longer than 120 chars";
  if (path.size() < 3) return "path shorter than 3 chars";
  size_t start = 0;
  while (start <= path.size()) {
    const size_t slash = path.find('/', start);
    const size_t end = slash == std::string::npos ? path.size() : slash;
    const std::string seg = path.substr(start, end - start);
    if (seg.empty() || !IsLowerAlnum(seg[0])) {
      return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'";
    }
    for (const char c : seg) {
      if (!IsRelPathChar(c)) {
        return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'";
      }
    }
    if (seg.size() > 64) {
      return "path segment '" + seg + "' longer than 64 chars";
    }
    if (seg.back() == '.') {
      return "path segment '" + seg + "' ends with '.' (unsafe on FAT32/Windows)";
    }
    const size_t dot = seg.find('.');
    const std::string stem = dot == std::string::npos ? seg : seg.substr(0, dot);
    if (IsReservedDosName(stem)) {
      return "path segment '" + seg + "' uses reserved DOS device name '" + stem + "'";
    }
    if (slash == std::string::npos) break;
    start = slash + 1;
  }
  return std::string();
}

bool IsLowerId(const std::string& value) {
  if (value.empty() || value.size() > 32) return false;
  if (!IsLowerAlnum(value[0])) return false;
  for (size_t i = 1; i < value.size(); ++i) {
    const char c = value[i];
    if (!(IsLowerAlnum(c) || c == '_')) return false;
  }
  return true;
}

bool IsBuildId(const std::string& value) {
  if (value.empty() || value.size() > 64) return false;
  const char first = value[0];
  if (!(IsLowerAlnum(first) || (first >= 'A' && first <= 'Z'))) return false;
  for (size_t i = 1; i < value.size(); ++i) {
    const char c = value[i];
    if (!(IsLowerAlnum(c) || (c >= 'A' && c <= 'Z') || c == '.' || c == '_' ||
          c == '-')) {
      return false;
    }
  }
  return true;
}

bool IsFormatToken(const std::string& value) {
  if (value.empty() || value.size() > 32) return false;
  if (!IsLowerAlnum(value[0])) return false;
  for (size_t i = 1; i < value.size(); ++i) {
    const char c = value[i];
    if (!(IsLowerAlnum(c) || c == '_' || c == '+' || c == '-')) return false;
  }
  return true;
}

bool IsSha256Hex(const std::string& value) {
  if (value.size() != 64) return false;
  for (const char c : value) {
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
  }
  return true;
}

bool IsDatasetToken(const std::string& value) {
  if (value.empty() || value.size() > 64) return false;
  if (!IsLowerAlnum(value[0])) return false;
  for (size_t i = 1; i < value.size(); ++i) {
    const char c = value[i];
    if (!(IsLowerAlnum(c) || c == '.' || c == '_' || c == '-')) return false;
  }
  return true;
}

bool IsLeapYear(int year) {
  return (year % 4 == 0 && year % 100 != 0) || (year % 400 == 0);
}

int DaysInMonth(int year, int month) {
  static const int kDays[] = {31, 28, 31, 30, 31, 30,
                              31, 31, 30, 31, 30, 31};
  if (month < 1 || month > 12) return 0;
  if (month == 2 && IsLeapYear(year)) return 29;
  return kDays[month - 1];
}

int ParseFixedDigits(const std::string& s, size_t pos, size_t count) {
  if (pos + count > s.size()) return -1;
  int value = 0;
  for (size_t i = 0; i < count; ++i) {
    const char c = s[pos + i];
    if (c < '0' || c > '9') return -1;
    value = value * 10 + (c - '0');
  }
  return value;
}

// Accepts ISO-8601 / RFC 3339 timestamps as produced by build_manifest.py,
// with optional fractional seconds and optional timezone (Z or +/-HH:MM).
bool IsValidTimestamp(const std::string& value) {
  if (value.size() < 19) return false;
  const int year = ParseFixedDigits(value, 0, 4);
  if (year < 0 || value[4] != '-') return false;
  const int month = ParseFixedDigits(value, 5, 2);
  if (month < 0 || value[7] != '-') return false;
  const int day = ParseFixedDigits(value, 8, 2);
  if (day < 1 || day > DaysInMonth(year, month)) return false;
  if (value[10] != 'T' && value[10] != 't' && value[10] != ' ') return false;
  const int hour = ParseFixedDigits(value, 11, 2);
  if (hour < 0 || hour > 23 || value[13] != ':') return false;
  const int minute = ParseFixedDigits(value, 14, 2);
  if (minute < 0 || minute > 59 || value[16] != ':') return false;
  const int second = ParseFixedDigits(value, 17, 2);
  if (second < 0 || second > 60) return false;
  size_t pos = 19;
  if (pos < value.size() && value[pos] == '.') {
    ++pos;
    const size_t frac_start = pos;
    while (pos < value.size() && value[pos] >= '0' && value[pos] <= '9') ++pos;
    if (pos == frac_start) return false;
  }
  if (pos == value.size()) return true;  // naive timestamp (fromisoformat-compatible)
  const char tz = value[pos];
  if (tz == 'Z' || tz == 'z') return pos + 1 == value.size();
  if (tz != '+' && tz != '-') return false;
  ++pos;
  const int off_hour = ParseFixedDigits(value, pos, 2);
  if (off_hour < 0 || off_hour > 23 || pos + 2 >= value.size() ||
      value[pos + 2] != ':') {
    return false;
  }
  const int off_min = ParseFixedDigits(value, pos + 3, 2);
  if (off_min < 0 || off_min > 59) return false;
  return pos + 5 == value.size();
}

bool IsOneOf(const std::string& value,
             std::initializer_list<const char*> choices) {
  for (const char* choice : choices) {
    if (value == choice) return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// JSON field helpers
// ---------------------------------------------------------------------------

struct Field {
  const JsonValue* value = nullptr;
  bool present = false;
};

bool CheckKeys(const JsonValue& obj, std::initializer_list<const char*> allowed,
               const std::string& loc, Status& err) {
  for (const auto& kv : obj.object_value) {
    bool ok = false;
    for (const char* key : allowed) {
      if (kv.first == key) {
        ok = true;
        break;
      }
    }
    if (!ok) {
      err = Invalid(loc + ": unexpected property '" + kv.first + "'");
      return false;
    }
  }
  return true;
}

Field Member(const JsonValue& obj, const char* key) {
  Field f;
  f.value = obj.find(key);
  f.present = f.value != nullptr;
  return f;
}

bool RequireMember(const Field& f, const char* key, const std::string& loc,
                   Status& err) {
  if (!f.present) {
    err = Invalid(loc + ": missing required property '" + key + "'");
    return false;
  }
  return true;
}

bool ReadString(const JsonValue& obj, const char* key, bool required,
                std::string& out, bool& present, const std::string& loc,
                Status& err) {
  const Field f = Member(obj, key);
  present = f.present;
  if (!f.present) {
    if (required) {
      err = Invalid(loc + ": missing required property '" + key + "'");
      return false;
    }
    out.clear();
    return true;
  }
  if (!f.value->is_string()) {
    err = Invalid(loc + "." + key + ": expected string");
    return false;
  }
  out = f.value->string_value;
  return true;
}

bool ReadStringField(const JsonValue& obj, const char* key, bool required,
                     std::string& out, const std::string& loc, Status& err) {
  bool present = false;
  return ReadString(obj, key, required, out, present, loc, err);
}

bool ReadBoolField(const JsonValue& obj, const char* key, bool required,
                   bool& out, const std::string& loc, Status& err) {
  const Field f = Member(obj, key);
  if (!f.present) {
    if (required) {
      err = Invalid(loc + ": missing required property '" + key + "'");
      return false;
    }
    return true;
  }
  if (!f.value->is_bool()) {
    err = Invalid(loc + "." + key + ": expected boolean");
    return false;
  }
  out = f.value->bool_value;
  return true;
}

bool ReadIntField(const JsonValue& obj, const char* key, bool required,
                  int64_t min_value, int64_t max_value, int64_t& out,
                  bool& present, const std::string& loc, Status& err) {
  const Field f = Member(obj, key);
  present = f.present;
  if (!f.present) {
    if (required) {
      err = Invalid(loc + ": missing required property '" + key + "'");
      return false;
    }
    return true;
  }
  if (!f.value->is_integer()) {
    err = Invalid(loc + "." + key + ": expected integer");
    return false;
  }
  const int64_t v = f.value->int_value;
  if (v < min_value || v > max_value) {
    err = Invalid(loc + "." + key + ": integer " + std::to_string(v) +
                  " out of range [" + std::to_string(min_value) + ", " +
                  std::to_string(max_value) + "]");
    return false;
  }
  out = v;
  return true;
}

bool ReadIntField(const JsonValue& obj, const char* key, bool required,
                  int64_t min_value, int64_t max_value, int64_t& out,
                  const std::string& loc, Status& err) {
  bool present = false;
  return ReadIntField(obj, key, required, min_value, max_value, out, present,
                      loc, err);
}

bool ReadNumberField(const JsonValue& obj, const char* key, bool required,
                     double min_value, double max_value, double& out,
                     bool& present, const std::string& loc, Status& err) {
  const Field f = Member(obj, key);
  present = f.present;
  if (!f.present) {
    if (required) {
      err = Invalid(loc + ": missing required property '" + key + "'");
      return false;
    }
    return true;
  }
  double value = 0.0;
  if (f.value->is_integer()) {
    value = static_cast<double>(f.value->int_value);
  } else if (f.value->is_real()) {
    value = f.value->real_value;
  } else {
    err = Invalid(loc + "." + key + ": expected number");
    return false;
  }
  if (!(value >= min_value && value <= max_value)) {
    err = Invalid(loc + "." + key + ": number out of range");
    return false;
  }
  out = value;
  return true;
}

bool RequireObject(const JsonValue& obj, const char* key,
                   const std::string& loc, const JsonValue*& out,
                   Status& err) {
  const Field f = Member(obj, key);
  if (!f.present) {
    err = Invalid(loc + ": missing required property '" + key + "'");
    return false;
  }
  if (!f.value->is_object()) {
    err = Invalid(loc + "." + key + ": expected object");
    return false;
  }
  out = f.value;
  return true;
}

// ---------------------------------------------------------------------------
// Type-specific meta validators
// ---------------------------------------------------------------------------

bool ParseTextureMeta(const JsonValue& meta, const std::string& loc,
                      TextureMeta& out, Status& err) {
  if (!CheckKeys(meta,
                 {"width", "height", "pixel_format", "srgb", "mip_count",
                  "pitch_bytes"},
                 loc, err)) {
    return false;
  }
  int64_t width = 0, height = 0, mip_count = 0;
  if (!ReadIntField(meta, "width", true, 1, 16384, width, loc, err) ||
      !ReadIntField(meta, "height", true, 1, 16384, height, loc, err) ||
      !ReadStringField(meta, "pixel_format", true, out.pixel_format, loc,
                       err) ||
      !ReadBoolField(meta, "srgb", true, out.srgb, loc, err) ||
      !ReadIntField(meta, "mip_count", true, 1, 16, mip_count, loc, err)) {
    return false;
  }
  if (!IsOneOf(out.pixel_format,
               {"rgba8", "bgra8", "bc1", "bc3", "bc4", "bc5", "bc6h", "bc7",
                "r8", "rg8", "rgba16f"})) {
    err = Invalid(loc + ".pixel_format: unsupported pixel format '" +
                  out.pixel_format + "'");
    return false;
  }
  int64_t pitch = 0;
  bool present = false;
  if (!ReadIntField(meta, "pitch_bytes", false, 1, kI64Max, pitch, present,
                    loc, err)) {
    return false;
  }
  out.width = static_cast<uint32_t>(width);
  out.height = static_cast<uint32_t>(height);
  out.mip_count = static_cast<uint32_t>(mip_count);
  out.has_pitch_bytes = present;
  out.pitch_bytes = present ? static_cast<uint64_t>(pitch) : 0;
  return true;
}

bool ParseAudioMeta(const JsonValue& meta, const std::string& loc,
                    AudioMeta& out, Status& err) {
  if (!CheckKeys(meta,
                 {"sample_rate", "channels", "sample_format", "duration_ms",
                  "loop", "bitrate_kbps"},
                 loc, err)) {
    return false;
  }
  int64_t sample_rate = 0, channels = 0, duration_ms = 0;
  if (!ReadIntField(meta, "sample_rate", true, 8000, 192000, sample_rate, loc,
                    err) ||
      !ReadIntField(meta, "channels", true, 1, 8, channels, loc, err) ||
      !ReadStringField(meta, "sample_format", true, out.sample_format, loc,
                       err) ||
      !ReadIntField(meta, "duration_ms", true, 1, kI64Max, duration_ms, loc,
                    err)) {
    return false;
  }
  if (!IsOneOf(out.sample_format,
               {"s16le", "f32le", "adpcm", "at9", "mp3", "vorbis"})) {
    err = Invalid(loc + ".sample_format: unsupported sample format '" +
                  out.sample_format + "'");
    return false;
  }
  if (!ReadBoolField(meta, "loop", false, out.loop, loc, err)) return false;
  int64_t bitrate = 0;
  bool present = false;
  if (!ReadIntField(meta, "bitrate_kbps", false, 8, 1536, bitrate, present,
                    loc, err)) {
    return false;
  }
  out.sample_rate = static_cast<uint32_t>(sample_rate);
  out.channels = static_cast<uint32_t>(channels);
  out.duration_ms = static_cast<uint64_t>(duration_ms);
  out.has_bitrate_kbps = present;
  out.bitrate_kbps = present ? static_cast<uint32_t>(bitrate) : 0;
  return true;
}

bool ParseVideoMeta(const JsonValue& meta, const std::string& loc,
                    VideoMeta& out, Status& err) {
  if (!CheckKeys(meta,
                 {"container", "video_codec", "width", "height",
                  "duration_ms", "fps", "has_audio", "audio_codec"},
                 loc, err)) {
    return false;
  }
  int64_t width = 0, height = 0, duration_ms = 0;
  if (!ReadStringField(meta, "container", true, out.container, loc, err) ||
      !ReadStringField(meta, "video_codec", true, out.video_codec, loc,
                       err) ||
      !ReadIntField(meta, "width", true, 16, 7680, width, loc, err) ||
      !ReadIntField(meta, "height", true, 16, 4320, height, loc, err) ||
      !ReadIntField(meta, "duration_ms", true, 1, kI64Max, duration_ms, loc,
                    err)) {
    return false;
  }
  if (out.container != "mp4") {
    err = Invalid(loc + ".container: unsupported container '" +
                  out.container + "'");
    return false;
  }
  if (!IsOneOf(out.video_codec, {"h264", "hevc"})) {
    err = Invalid(loc + ".video_codec: unsupported codec '" +
                  out.video_codec + "'");
    return false;
  }
  double fps = 0.0;
  bool fps_present = false;
  if (!ReadNumberField(meta, "fps", false, 1.0, 240.0, fps, fps_present, loc,
                       err)) {
    return false;
  }
  bool has_audio = false;
  bool has_audio_present = false;
  {
    const Field f = Member(meta, "has_audio");
    has_audio_present = f.present;
    if (f.present) {
      if (!f.value->is_bool()) {
        err = Invalid(loc + ".has_audio: expected boolean");
        return false;
      }
      has_audio = f.value->bool_value;
    }
  }
  std::string audio_codec;
  bool audio_codec_present = false;
  if (!ReadString(meta, "audio_codec", false, audio_codec,
                  audio_codec_present, loc, err)) {
    return false;
  }
  if (audio_codec_present && audio_codec.size() > 32) {
    err = Invalid(loc + ".audio_codec: string longer than maxLength 32");
    return false;
  }
  out.width = static_cast<uint32_t>(width);
  out.height = static_cast<uint32_t>(height);
  out.duration_ms = static_cast<uint64_t>(duration_ms);
  out.has_fps = fps_present;
  out.fps = fps_present ? fps : 0.0;
  out.has_has_audio = has_audio_present;
  out.has_audio = has_audio;
  out.has_audio_codec = audio_codec_present;
  out.audio_codec = audio_codec;
  return true;
}

bool ParseFontMeta(const JsonValue& meta, const std::string& loc,
                   FontMeta& out, Status& err) {
  if (!CheckKeys(meta, {"family", "style", "glyph_count", "kind"}, loc, err)) {
    return false;
  }
  int64_t glyph_count = 0;
  if (!ReadStringField(meta, "family", true, out.family, loc, err) ||
      !ReadStringField(meta, "style", true, out.style, loc, err) ||
      !ReadIntField(meta, "glyph_count", true, 0, 131072, glyph_count, loc,
                    err) ||
      !ReadStringField(meta, "kind", true, out.kind, loc, err)) {
    return false;
  }
  if (out.family.empty() || out.family.size() > 64) {
    err = Invalid(loc + ".family: length must be 1..64");
    return false;
  }
  if (out.style.empty() || out.style.size() > 32) {
    err = Invalid(loc + ".style: length must be 1..32");
    return false;
  }
  if (!IsOneOf(out.kind, {"truetype", "opentype", "atlas"})) {
    err = Invalid(loc + ".kind: unsupported font kind '" + out.kind + "'");
    return false;
  }
  out.glyph_count = static_cast<uint32_t>(glyph_count);
  return true;
}

bool ParseDataMeta(const JsonValue& meta, const std::string& loc,
                   DataMeta& out, Status& err) {
  if (!CheckKeys(meta, {"dataset", "encoding", "schema"}, loc, err)) {
    return false;
  }
  if (!ReadStringField(meta, "dataset", true, out.dataset, loc, err) ||
      !ReadStringField(meta, "encoding", true, out.encoding, loc, err)) {
    return false;
  }
  if (!IsDatasetToken(out.dataset)) {
    err = Invalid(loc + ".dataset: must match [a-z0-9][a-z0-9._-]* (max 64)");
    return false;
  }
  if (!IsOneOf(out.encoding, {"utf-8", "binary"})) {
    err = Invalid(loc + ".encoding: unsupported encoding '" + out.encoding +
                  "'");
    return false;
  }
  if (!ReadStringField(meta, "schema", false, out.schema, loc, err)) {
    return false;
  }
  out.has_schema = meta.contains("schema");
  if (out.schema.size() > 128) {
    err = Invalid(loc + ".schema: string longer than maxLength 128");
    return false;
  }
  return true;
}

bool ParseShaderMeta(const JsonValue& meta, const std::string& loc,
                     ShaderMeta& out, Status& err) {
  if (!CheckKeys(meta, {"stage", "dialect"}, loc, err)) return false;
  if (!ReadStringField(meta, "stage", true, out.stage, loc, err) ||
      !ReadStringField(meta, "dialect", true, out.dialect, loc, err)) {
    return false;
  }
  if (!IsOneOf(out.stage, {"vertex", "fragment", "compute", "fetch"})) {
    err = Invalid(loc + ".stage: unsupported shader stage '" + out.stage + "'");
    return false;
  }
  if (out.dialect.empty() || out.dialect.size() > 64) {
    err = Invalid(loc + ".dialect: length must be 1..64");
    return false;
  }
  return true;
}

bool ParseRawMeta(const JsonValue& meta, const std::string& loc,
                  RawMeta& out, Status& err) {
  if (!CheckKeys(meta, {"category"}, loc, err)) return false;
  if (!ReadStringField(meta, "category", true, out.category, loc, err)) {
    return false;
  }
  if (out.category.empty() || out.category.size() > 64) {
    err = Invalid(loc + ".category: length must be 1..64");
    return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Structural parsers
// ---------------------------------------------------------------------------

bool ParseAlignmentPolicy(const JsonValue& root, ManifestInfo& info,
                          Status& err) {
  const JsonValue* policy = nullptr;
  if (!RequireObject(root, "alignment_policy", "$", policy, err)) return false;
  const std::string loc = "$.alignment_policy";
  if (!CheckKeys(*policy,
                 {"min_entry_alignment", "page_alignment",
                  "direct_memory_alignment"},
                 loc, err)) {
    return false;
  }
  int64_t min_align = 0, page_align = 0, direct_align = 0;
  if (!ReadIntField(*policy, "min_entry_alignment", true, 0, 65536,
                    min_align, loc, err) ||
      !ReadIntField(*policy, "page_alignment", true, 0, 65536, page_align,
                    loc, err) ||
      !ReadIntField(*policy, "direct_memory_alignment", true, 0, 2097152,
                    direct_align, loc, err)) {
    return false;
  }
  if (min_align != 16 && min_align != 64 && min_align != 256 &&
      min_align != 4096) {
    err = Invalid(loc +
                  ".min_entry_alignment: must be one of 16, 64, 256, 4096");
    return false;
  }
  if (page_align != 4096) {
    err = Invalid(loc + ".page_alignment: must be 4096");
    return false;
  }
  if (direct_align < 4096 || direct_align > 2097152 ||
      direct_align % 4096 != 0) {
    err = Invalid(loc +
                  ".direct_memory_alignment: must be a 4096 multiple in "
                  "[4096, 2097152]");
    return false;
  }
  info.min_entry_alignment = static_cast<uint32_t>(min_align);
  info.page_alignment = static_cast<uint32_t>(page_align);
  info.direct_memory_alignment = static_cast<uint32_t>(direct_align);
  return true;
}

bool ParseIoHints(const JsonValue& root, ManifestInfo& info, Status& err) {
  const Field f = Member(root, "io_hints");
  if (!f.present) {
    info.has_io_hints = false;
    return true;
  }
  if (!f.value->is_object()) {
    err = Invalid("$.io_hints: expected object");
    return false;
  }
  const std::string loc = "$.io_hints";
  if (!CheckKeys(*f.value,
                 {"default_chunk_bytes", "worker_threads", "max_open_fds"},
                 loc, err)) {
    return false;
  }
  int64_t chunk = 262144, workers = 2, fds = 32;
  if (!ReadIntField(*f.value, "default_chunk_bytes", false, 4096, 16777216,
                    chunk, loc, err) ||
      !ReadIntField(*f.value, "worker_threads", false, 0, 16, workers, loc,
                    err) ||
      !ReadIntField(*f.value, "max_open_fds", false, 1, 1024, fds, loc, err)) {
    return false;
  }
  info.has_io_hints = true;
  info.default_chunk_bytes = static_cast<uint32_t>(chunk);
  info.worker_threads = static_cast<uint32_t>(workers);
  info.max_open_fds = static_cast<uint32_t>(fds);
  return true;
}

bool ParsePacks(const JsonValue& root, std::vector<PackEntry>& packs,
                std::map<std::string, uint32_t>& pack_index_by_id,
                std::set<std::string>& pack_paths, Status& err) {
  const Field f = Member(root, "packs");
  if (!RequireMember(f, "packs", "$", err)) return false;
  if (!f.value->is_array()) {
    err = Invalid("$.packs: expected array");
    return false;
  }
  const auto& arr = f.value->array_value;
  if (arr.empty() || arr.size() > 64) {
    err = Invalid("$.packs: array size must be in [1, 64]");
    return false;
  }
  packs.reserve(arr.size());
  for (size_t i = 0; i < arr.size(); ++i) {
    const JsonValue& item = arr[i];
    const std::string loc = "$.packs[" + std::to_string(i) + "]";
    if (!item.is_object()) {
      err = Invalid(loc + ": expected object");
      return false;
    }
    if (!CheckKeys(item, {"id", "path", "kind", "bytes", "sha256", "priority"},
                   loc, err)) {
      return false;
    }
    PackEntry pack;
    int64_t bytes = 0, priority = 0;
    if (!ReadStringField(item, "id", true, pack.id, loc, err) ||
        !ReadStringField(item, "path", true, pack.path, loc, err) ||
        !ReadStringField(item, "kind", true, pack.kind, loc, err) ||
        !ReadIntField(item, "bytes", true, 1, 2147483648LL, bytes, loc, err) ||
        !ReadStringField(item, "sha256", true, pack.sha256, loc, err) ||
        !ReadIntField(item, "priority", true, 0, 255, priority, loc, err)) {
      return false;
    }
    if (!IsLowerId(pack.id)) {
      err = Invalid(loc + ".id: must match ^[a-z0-9][a-z0-9_]*$ (max 32)");
      return false;
    }
    const std::string path_problem = RelPathProblem(pack.path);
    if (!path_problem.empty()) {
      err = Invalid(loc + ".path '" + pack.path + "': " + path_problem);
      return false;
    }
    if (!IsOneOf(pack.kind, {"core", "ui", "texture", "audio", "video",
                             "data", "font", "misc"})) {
      err = Invalid(loc + ".kind: unsupported pack kind '" + pack.kind + "'");
      return false;
    }
    if (!IsSha256Hex(pack.sha256)) {
      err = Invalid(loc + ".sha256: expected 64 lowercase hex characters");
      return false;
    }
    if (pack_index_by_id.find(pack.id) != pack_index_by_id.end()) {
      err = Invalid(loc + ": duplicate pack id '" + pack.id + "'");
      return false;
    }
    if (!pack_paths.insert(pack.path).second) {
      err = Invalid(loc + ": duplicate pack path '" + pack.path + "'");
      return false;
    }
    pack.bytes = static_cast<uint64_t>(bytes);
    pack.priority = static_cast<uint32_t>(priority);
    pack_index_by_id.emplace(pack.id, static_cast<uint32_t>(packs.size()));
    packs.push_back(std::move(pack));
  }
  return true;
}

bool ParseDeps(const JsonValue& item, std::vector<std::string>& deps,
               const std::string& loc, Status& err) {
  const Field f = Member(item, "deps");
  if (!f.present) return true;
  if (!f.value->is_array()) {
    err = Invalid(loc + ".deps: expected array");
    return false;
  }
  const auto& arr = f.value->array_value;
  if (arr.size() > 64) {
    err = Invalid(loc + ".deps: array has more than 64 items");
    return false;
  }
  std::set<std::string> seen;
  for (size_t j = 0; j < arr.size(); ++j) {
    if (!arr[j].is_string()) {
      err = Invalid(loc + ".deps[" + std::to_string(j) + "]: expected string");
      return false;
    }
    const std::string& dep = arr[j].string_value;
    const std::string problem = RelPathProblem(dep);
    if (!problem.empty()) {
      err = Invalid(loc + ".deps[" + std::to_string(j) + "] '" + dep +
                    "': " + problem);
      return false;
    }
    if (!seen.insert(dep).second) {
      err = Invalid(loc + ".deps: duplicate dependency '" + dep + "'");
      return false;
    }
    deps.push_back(dep);
  }
  return true;
}

bool ParseBlocks(const JsonValue& item, std::vector<AssetBlock>& blocks,
                 bool& has_blocks, const std::string& loc, Status& err) {
  const Field f = Member(item, "blocks");
  has_blocks = f.present;
  if (!f.present) return true;
  if (!f.value->is_array()) {
    err = Invalid(loc + ".blocks: expected array");
    return false;
  }
  const auto& arr = f.value->array_value;
  if (arr.empty() || arr.size() > 65536) {
    err = Invalid(loc + ".blocks: array size must be in [1, 65536]");
    return false;
  }
  blocks.reserve(arr.size());
  for (size_t j = 0; j < arr.size(); ++j) {
    const JsonValue& blk = arr[j];
    const std::string bloc = loc + ".blocks[" + std::to_string(j) + "]";
    if (!blk.is_object()) {
      err = Invalid(bloc + ": expected object");
      return false;
    }
    if (!CheckKeys(blk, {"offset", "size", "raw_size"}, bloc, err)) {
      return false;
    }
    int64_t off = 0, size = 0, raw = 0;
    if (!ReadIntField(blk, "offset", true, 0, kI64Max, off, bloc, err) ||
        !ReadIntField(blk, "size", true, 1, kI64Max, size, bloc, err) ||
        !ReadIntField(blk, "raw_size", true, 1, kI64Max, raw, bloc, err)) {
      return false;
    }
    AssetBlock block;
    block.offset = static_cast<uint64_t>(off);
    block.size = static_cast<uint64_t>(size);
    block.raw_size = static_cast<uint64_t>(raw);
    blocks.push_back(block);
  }
  return true;
}

bool ParseMetaForType(const JsonValue& item, AssetCategory category,
                      const std::string& loc, AssetMeta& meta, Status& err) {
  const JsonValue* meta_obj = nullptr;
  if (!RequireObject(item, "meta", loc, meta_obj, err)) return false;
  const std::string mloc = loc + ".meta";
  switch (category) {
    case AssetCategory::Texture:
      return ParseTextureMeta(*meta_obj, mloc, meta.texture, err);
    case AssetCategory::Audio:
      return ParseAudioMeta(*meta_obj, mloc, meta.audio, err);
    case AssetCategory::Video:
      return ParseVideoMeta(*meta_obj, mloc, meta.video, err);
    case AssetCategory::Font:
      return ParseFontMeta(*meta_obj, mloc, meta.font, err);
    case AssetCategory::Data:
      return ParseDataMeta(*meta_obj, mloc, meta.data, err);
    case AssetCategory::Shader:
      return ParseShaderMeta(*meta_obj, mloc, meta.shader, err);
    case AssetCategory::Raw:
      return ParseRawMeta(*meta_obj, mloc, meta.raw, err);
  }
  err = Invalid(mloc + ": unsupported asset type");
  return false;
}

bool IsValidAlignValue(int64_t align) {
  switch (align) {
    case 16: case 32: case 64: case 128: case 256: case 512: case 1024:
    case 2048: case 4096: case 8192: case 16384: case 32768: case 65536:
      return true;
    default:
      return false;
  }
}

bool ParseEntries(const JsonValue& root,
                  const std::map<std::string, uint32_t>& pack_index_by_id,
                  const std::vector<PackEntry>& packs,
                  const std::set<std::string>& pack_paths,
                  std::vector<AssetEntry>& entries, Status& err) {
  const Field f = Member(root, "entries");
  if (!RequireMember(f, "entries", "$", err)) return false;
  if (!f.value->is_array()) {
    err = Invalid("$.entries: expected array");
    return false;
  }
  const auto& arr = f.value->array_value;
  if (arr.size() > 200000) {
    err = Invalid("$.entries: array has more than 200000 items");
    return false;
  }
  entries.reserve(arr.size());
  std::map<std::string, uint32_t> path_index;
  std::map<uint32_t, std::vector<std::pair<uint64_t, uint64_t>>> intervals;

  for (size_t i = 0; i < arr.size(); ++i) {
    const JsonValue& item = arr[i];
    const std::string loc = "$.entries[" + std::to_string(i) + "]";
    if (!item.is_object()) {
      err = Invalid(loc + ": expected object");
      return false;
    }
    if (!CheckKeys(item,
                   {"path", "type", "format", "storage", "pack", "offset",
                    "size", "raw_size", "codec", "align", "residency",
                    "priority", "gpu_direct", "chunk_size", "blocks",
                    "sha256", "deps", "meta"},
                   loc, err)) {
      return false;
    }

    AssetEntry e;
    e.index = static_cast<uint32_t>(i);
    std::string type_str, storage_str, codec_str, residency_str;
    int64_t size = 0, raw_size = 0, align = 0, priority = 0;
    if (!ReadStringField(item, "path", true, e.path, loc, err) ||
        !ReadStringField(item, "type", true, type_str, loc, err) ||
        !ReadStringField(item, "format", true, e.format, loc, err) ||
        !ReadStringField(item, "storage", true, storage_str, loc, err) ||
        !ReadIntField(item, "size", true, 1, kI64Max, size, loc, err) ||
        !ReadIntField(item, "raw_size", true, 1, kI64Max, raw_size, loc,
                      err) ||
        !ReadStringField(item, "codec", true, codec_str, loc, err) ||
        !ReadIntField(item, "align", true, 0, kI64Max, align, loc, err) ||
        !ReadStringField(item, "residency", true, residency_str, loc, err) ||
        !ReadIntField(item, "priority", true, 0, 255, priority, loc, err)) {
      return false;
    }
    const std::string eloc = loc + "(" + e.path + ")";

    const std::string path_problem = RelPathProblem(e.path);
    if (!path_problem.empty()) {
      err = Invalid(eloc + ": " + path_problem);
      return false;
    }
    if (path_index.find(e.path) != path_index.end()) {
      err = Invalid(eloc + ": duplicate entry path (also at index " +
                    std::to_string(path_index[e.path]) + ")");
      return false;
    }

    const auto category = parse_asset_category(type_str);
    if (!category) {
      err = Invalid(loc + ".type: unsupported asset type '" + type_str + "'");
      return false;
    }
    e.type = *category;
    if (!IsFormatToken(e.format)) {
      err = Invalid(eloc + ".format: must match [a-z0-9][a-z0-9_+-]* (max 32)");
      return false;
    }
    const auto storage = parse_asset_storage(storage_str);
    if (!storage) {
      err = Invalid(loc + ".storage: unsupported storage '" + storage_str + "'");
      return false;
    }
    e.storage = *storage;
    const auto codec = parse_asset_codec(codec_str);
    if (!codec) {
      err = Invalid(loc + ".codec: unsupported codec '" + codec_str + "'");
      return false;
    }
    e.codec = *codec;
    if (!IsValidAlignValue(align)) {
      err = Invalid(eloc + ".align: must be a power of two in [16, 65536]");
      return false;
    }
    e.align = static_cast<uint32_t>(align);
    const auto residency = parse_asset_residency(residency_str);
    if (!residency) {
      err = Invalid(loc + ".residency: unsupported residency '" +
                    residency_str + "'");
      return false;
    }
    e.residency = *residency;
    e.size = static_cast<uint64_t>(size);
    e.raw_size = static_cast<uint64_t>(raw_size);
    e.priority = static_cast<uint32_t>(priority);

    // Optional fields and presence flags.
    std::string pack_str;
    bool has_pack = false;
    if (!ReadString(item, "pack", false, pack_str, has_pack, loc, err)) {
      return false;
    }
    int64_t offset = 0;
    bool has_offset = false;
    if (!ReadIntField(item, "offset", false, 0, kI64Max, offset, has_offset,
                      loc, err)) {
      return false;
    }
    if (!ReadBoolField(item, "gpu_direct", false, e.gpu_direct, loc, err)) {
      return false;
    }
    int64_t chunk_size = 0;
    bool has_chunk_size = false;
    if (!ReadIntField(item, "chunk_size", false, 4096, 16777216, chunk_size,
                      has_chunk_size, loc, err)) {
      return false;
    }
    if (has_chunk_size) {
      e.has_chunk_size = true;
      e.chunk_size = static_cast<uint32_t>(chunk_size);
    }
    bool has_blocks = false;
    if (!ParseBlocks(item, e.blocks, has_blocks, eloc, err)) return false;

    std::string sha256;
    bool has_sha256 = false;
    if (!ReadString(item, "sha256", false, sha256, has_sha256, eloc, err)) {
      return false;
    }
    if (has_sha256) {
      if (!IsSha256Hex(sha256)) {
        err = Invalid(eloc + ".sha256: expected 64 lowercase hex characters");
        return false;
      }
      e.has_sha256 = true;
      e.sha256 = sha256;
    }
    if (!ParseDeps(item, e.deps, eloc, err)) return false;
    for (const auto& dep : e.deps) {
      if (dep == e.path) {
        err = Invalid(eloc + ": depends on itself");
        return false;
      }
    }
    if (!ParseMetaForType(item, e.type, loc, e.meta, err)) return false;

    // Global conditional: codec=none requires raw_size == size.
    if (e.codec == AssetCodec::None && e.size != e.raw_size) {
      err = Invalid(eloc + ": codec=none requires raw_size == size (" +
                    std::to_string(e.raw_size) + " != " +
                    std::to_string(e.size) + ")");
      return false;
    }

    // GPU direct rule.
    if (e.gpu_direct) {
      if (e.type != AssetCategory::Texture) {
        err = Invalid(eloc + ": gpu_direct is only valid for textures");
        return false;
      }
      if (e.align < 256) {
        err = Invalid(eloc + ": gpu_direct textures need align >= 256");
        return false;
      }
    }

    if (e.storage == AssetStorage::Pack) {
      if (!has_pack || !has_offset) {
        err = Invalid(eloc + ": storage=pack requires 'pack' and 'offset'");
        return false;
      }
      if (!IsLowerId(pack_str)) {
        err = Invalid(eloc + ".pack: must match ^[a-z0-9][a-z0-9_]*$ (max 32)");
        return false;
      }
      const auto pit = pack_index_by_id.find(pack_str);
      if (pit == pack_index_by_id.end()) {
        err = Invalid(eloc + ": pack '" + pack_str +
                      "' is not declared in packs[]");
        return false;
      }
      e.pack_id = pack_str;
      e.pack_index = static_cast<int32_t>(pit->second);
      e.offset = static_cast<uint64_t>(offset);
      const uint64_t pack_bytes = packs[pit->second].bytes;
      if (e.offset > pack_bytes || e.size > pack_bytes - e.offset) {
        err = Invalid(eloc + ": range " + std::to_string(e.offset) + "+" +
                      std::to_string(e.size) + " exceeds pack '" + pack_str +
                      "' bytes " + std::to_string(pack_bytes));
        return false;
      }
      if (e.offset % e.align != 0) {
        err = Invalid(eloc + ": offset " + std::to_string(e.offset) +
                      " is not aligned to " + std::to_string(e.align));
        return false;
      }
      intervals[static_cast<uint32_t>(pit->second)].emplace_back(
          e.offset, e.offset + e.size);

      if (e.residency == AssetResidency::Stream) {
        if (!(e.type == AssetCategory::Texture ||
              e.type == AssetCategory::Audio ||
              e.type == AssetCategory::Video ||
              e.type == AssetCategory::Raw)) {
          err = Invalid(eloc + ": residency=stream is not allowed for type " +
                        type_str);
          return false;
        }
        if (e.codec != AssetCodec::None) {
          err = Invalid(eloc + ": residency=stream requires codec=none");
          return false;
        }
        if (has_blocks) {
          err = Invalid(eloc + ": residency=stream must not use blocks");
          return false;
        }
        if (!e.has_chunk_size) {
          err = Invalid(eloc + ": residency=stream requires chunk_size");
          return false;
        }
        if (e.align < 4096) {
          err = Invalid(eloc +
                        ": residency=stream requires page alignment (align >= "
                        "4096)");
          return false;
        }
        if (e.offset % 4096 != 0) {
          err = Invalid(eloc + ": residency=stream offset " +
                        std::to_string(e.offset) + " is not 4 KiB aligned");
          return false;
        }
      }

      if (has_blocks) {
        if (e.codec != AssetCodec::Zlib) {
          err = Invalid(eloc + ": blocks are only valid with codec=zlib");
          return false;
        }
        uint64_t cursor = e.offset;
        uint64_t sum_size = 0;
        uint64_t sum_raw = 0;
        for (size_t bi = 0; bi < e.blocks.size(); ++bi) {
          const AssetBlock& blk = e.blocks[bi];
          const std::string bmsg = eloc + ": block " + std::to_string(bi);
          if (bi == 0 && blk.offset != e.offset) {
            err = Invalid(eloc + ": blocks[0].offset " +
                          std::to_string(blk.offset) + " != entry offset " +
                          std::to_string(e.offset));
            return false;
          }
          if (blk.offset != cursor) {
            err = Invalid(bmsg + " offset " + std::to_string(blk.offset) +
                          " is not contiguous (expected " +
                          std::to_string(cursor) + ")");
            return false;
          }
          if (blk.offset % 16 != 0) {
            err = Invalid(bmsg + " offset " + std::to_string(blk.offset) +
                          " not 16-byte aligned");
            return false;
          }
          if (blk.size >= blk.raw_size) {
            err = Invalid(bmsg + " compressed size " +
                          std::to_string(blk.size) + " >= raw size " +
                          std::to_string(blk.raw_size));
            return false;
          }
          if (blk.offset > pack_bytes || blk.size > pack_bytes - blk.offset) {
            err = Invalid(bmsg + " range exceeds pack '" + pack_str + "' size");
            return false;
          }
          if (blk.offset > kI64Max || blk.size > kI64Max ||
              cursor > kI64Max - blk.size) {
            err = Invalid(bmsg + " overflows 64-bit offset arithmetic");
            return false;
          }
          cursor = blk.offset + blk.size;
          if (blk.size > kI64Max - sum_size ||
              blk.raw_size > kI64Max - sum_raw) {
            err = Invalid(eloc + ": block table sums overflow");
            return false;
          }
          sum_size += blk.size;
          sum_raw += blk.raw_size;
        }
        if (sum_size != e.size) {
          err = Invalid(eloc + ": sum(block.size) " +
                        std::to_string(sum_size) + " != entry size " +
                        std::to_string(e.size));
          return false;
        }
        if (sum_raw != e.raw_size) {
          err = Invalid(eloc + ": sum(block.raw_size) " +
                        std::to_string(sum_raw) + " != entry raw_size " +
                        std::to_string(e.raw_size));
          return false;
        }
      } else if (e.codec == AssetCodec::Zlib) {
        if (e.size >= e.raw_size) {
          err = Invalid(eloc + ": zlib entry must shrink (size " +
                        std::to_string(e.size) + " >= raw_size " +
                        std::to_string(e.raw_size) + ")");
          return false;
        }
      }
    } else {  // loose
      if (has_pack || has_offset || has_blocks) {
        err = Invalid(eloc +
                      ": loose entry must not have 'pack', 'offset' or "
                      "'blocks'");
        return false;
      }
      if (pack_paths.find(e.path) != pack_paths.end()) {
        err = Invalid(eloc + ": loose entry path collides with a pack path");
        return false;
      }
      if (e.codec != AssetCodec::None) {
        err = Invalid(eloc + ": loose entries must use codec=none");
        return false;
      }
      if (e.residency == AssetResidency::Stream) {
        err = Invalid(eloc + ": residency=stream requires storage=pack");
        return false;
      }
      e.pack_id.clear();
      e.pack_index = -1;
      e.offset = 0;
    }

    // zlib conditional rules (schema allOf).
    if (e.codec == AssetCodec::Zlib) {
      if (!(e.residency == AssetResidency::Preload ||
            e.residency == AssetResidency::OnDemand)) {
        err = Invalid(eloc + ": codec=zlib requires residency preload/ondemand");
        return false;
      }
      if (!(e.type == AssetCategory::Data || e.type == AssetCategory::Font ||
            e.type == AssetCategory::Shader || e.type == AssetCategory::Raw ||
            e.type == AssetCategory::Texture)) {
        err = Invalid(eloc + ": codec=zlib is not allowed for type " +
                      type_str);
        return false;
      }
    }

    // Type-specific semantic checks.
    if (e.type == AssetCategory::Texture) {
      const uint32_t m = std::max(e.meta.texture.width, e.meta.texture.height);
      uint32_t max_mips = 0;
      for (uint32_t v = m; v > 0; v >>= 1) ++max_mips;
      if (e.meta.texture.mip_count > max_mips) {
        err = Invalid(eloc + ": mip_count " +
                      std::to_string(e.meta.texture.mip_count) + " exceeds " +
                      std::to_string(max_mips) + " for " +
                      std::to_string(e.meta.texture.width) + "x" +
                      std::to_string(e.meta.texture.height));
        return false;
      }
    } else if (e.type == AssetCategory::Audio) {
      const AudioMeta& am = e.meta.audio;
      if (e.codec == AssetCodec::None &&
          (am.sample_format == "s16le" || am.sample_format == "f32le")) {
        const long double bps =
            am.sample_format == "s16le" ? 2.0L : 4.0L;
        const long double sr = static_cast<long double>(am.sample_rate);
        const long double ch = static_cast<long double>(am.channels);
        const long double expected =
            (sr * static_cast<long double>(am.duration_ms) / 1000.0L) * ch *
            bps;
        const long double tolerance = sr * ch * bps / 10.0L + 64.0L;
        if (std::fabs(expected - static_cast<long double>(e.raw_size)) >
            tolerance) {
          err = Invalid(eloc + ": raw_size " + std::to_string(e.raw_size) +
                        " does not match PCM estimate");
          return false;
        }
      }
    }

    path_index.emplace(e.path, static_cast<uint32_t>(entries.size()));
    entries.push_back(std::move(e));
  }

  // Overlap detection inside each pack.
  for (const auto& kv : intervals) {
    std::vector<std::pair<uint64_t, uint64_t>> spans = kv.second;
    std::sort(spans.begin(), spans.end());
    for (size_t j = 1; j < spans.size(); ++j) {
      if (spans[j].first < spans[j - 1].second) {
        err = Invalid("pack '" + packs[kv.first].id + "': overlapping entries [" +
                      std::to_string(spans[j - 1].first) + "," +
                      std::to_string(spans[j - 1].second) + ") and [" +
                      std::to_string(spans[j].first) + "," +
                      std::to_string(spans[j].second) + ")");
        return false;
      }
    }
  }

  // Dependency existence check.
  for (const AssetEntry& e : entries) {
    for (const std::string& dep : e.deps) {
      if (path_index.find(dep) == path_index.end()) {
        err = Invalid("$.entries[" + std::to_string(e.index) + "](" + e.path +
                      "): dependency '" + dep + "' is not in entries");
        return false;
      }
    }
  }

  // Iterative DFS dependency-cycle check (avoids recursion depth limits).
  std::vector<uint8_t> state(entries.size(), 0);
  for (size_t root_idx = 0; root_idx < entries.size(); ++root_idx) {
    if (state[root_idx] != 0) continue;
    std::vector<uint32_t> stack;
    std::vector<size_t> edge_pos;
    stack.push_back(static_cast<uint32_t>(root_idx));
    edge_pos.push_back(0);
    state[root_idx] = 1;
    while (!stack.empty()) {
      const uint32_t u = stack.back();
      const AssetEntry& e = entries[u];
      if (edge_pos.back() < e.deps.size()) {
        const std::string& dep = e.deps[edge_pos.back()++];
        const uint32_t v = path_index[dep];
        if (state[v] == 1) {
          std::string cycle;
          bool started = false;
          for (const uint32_t node : stack) {
            if (node == v) started = true;
            if (started) {
              if (!cycle.empty()) cycle += " -> ";
              cycle += entries[node].path;
            }
          }
          cycle += " -> " + dep;
          err = Invalid("dependency cycle: " + cycle);
          return false;
        }
        if (state[v] == 0) {
          stack.push_back(v);
          edge_pos.push_back(0);
          state[v] = 1;
        }
      } else {
        state[u] = 2;
        stack.pop_back();
        edge_pos.pop_back();
      }
    }
  }

  return true;
}

}  // namespace

Status parse_manifest_document(std::string_view json, ManifestInfo& info,
                               std::vector<PackEntry>& packs,
                               std::vector<AssetEntry>& entries) {
  JsonParseResult parsed = parse_json_strict(json);
  if (!parsed.ok) {
    return Status::Error(ErrorCode::ManifestParseFailed,
                         "manifest JSON parse error: " + parsed.error);
  }
  const JsonValue& root = parsed.value;
  if (!root.is_object()) {
    return Invalid("$: manifest root must be an object");
  }
  Status err;
  if (!CheckKeys(root,
                 {"schema", "manifest_version", "game_id", "build_id",
                  "generated_utc", "generator", "asset_root", "byte_order",
                  "alignment_policy", "io_hints", "packs", "entries"},
                 "$", err)) {
    return err;
  }

  ManifestInfo out_info;
  int64_t manifest_version = 0;
  if (!ReadStringField(root, "schema", true, out_info.schema, "$", err)) {
    return err;
  }
  if (out_info.schema != kManifestSchemaId) {
    return Invalid("$.schema: expected const '" +
                   std::string(kManifestSchemaId) + "'");
  }
  if (!ReadIntField(root, "manifest_version", true, 1, 4294967295LL,
                    manifest_version, "$", err)) {
    return err;
  }
  out_info.manifest_version = static_cast<uint32_t>(manifest_version);
  if (!ReadStringField(root, "game_id", true, out_info.game_id, "$", err)) {
    return err;
  }
  if (out_info.game_id != kManifestGameId) {
    return Invalid("$.game_id: expected const '" +
                   std::string(kManifestGameId) + "'");
  }
  if (!ReadStringField(root, "build_id", true, out_info.build_id, "$", err)) {
    return err;
  }
  if (!IsBuildId(out_info.build_id)) {
    return Invalid("$.build_id: must match ^[A-Za-z0-9][A-Za-z0-9._-]*$ (max 64)");
  }
  if (!ReadStringField(root, "generated_utc", true, out_info.generated_utc,
                       "$", err)) {
    return err;
  }
  if (!IsValidTimestamp(out_info.generated_utc)) {
    return Invalid("$.generated_utc: invalid RFC 3339 date-time '" +
                   out_info.generated_utc + "'");
  }
  bool generator_present = false;
  if (!ReadString(root, "generator", false, out_info.generator,
                  generator_present, "$", err)) {
    return err;
  }
  out_info.has_generator = generator_present;
  if (out_info.generator.size() > 128) {
    return Invalid("$.generator: string longer than maxLength 128");
  }
  if (!ReadStringField(root, "asset_root", true, out_info.asset_root, "$",
                       err)) {
    return err;
  }
  if (out_info.asset_root != kManifestPs4AssetRoot) {
    return Invalid("$.asset_root: expected const '" +
                   std::string(kManifestPs4AssetRoot) + "'");
  }
  if (!ReadStringField(root, "byte_order", true, out_info.byte_order, "$",
                       err)) {
    return err;
  }
  if (out_info.byte_order != "little") {
    return Invalid("$.byte_order: expected const 'little'");
  }
  if (!ParseAlignmentPolicy(root, out_info, err)) return err;
  if (!ParseIoHints(root, out_info, err)) return err;

  std::vector<PackEntry> out_packs;
  std::map<std::string, uint32_t> pack_index_by_id;
  std::set<std::string> pack_paths;
  if (!ParsePacks(root, out_packs, pack_index_by_id, pack_paths, err)) {
    return err;
  }
  std::vector<AssetEntry> out_entries;
  if (!ParseEntries(root, pack_index_by_id, out_packs, pack_paths,
                    out_entries, err)) {
    return err;
  }

  info = std::move(out_info);
  packs = std::move(out_packs);
  entries = std::move(out_entries);
  return Status::Ok();
}

}  // namespace dg::assets::detail
