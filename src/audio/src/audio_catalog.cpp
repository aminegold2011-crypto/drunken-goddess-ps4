#include "dg/audio/audio_catalog.hpp"

#include "src/text/json_lite.h"

#include <cmath>
#include <fstream>
#include <limits>
#include <set>
#include <sstream>
#include <utility>

namespace dg::audio {
namespace {

using dg::text::JsonValue;

bool setError(std::string* error, const std::string& message) {
  if (error != nullptr) *error = message;
  return false;
}

const JsonValue* member(const JsonValue& object, std::string_view key) {
  if (!object.is_object()) return nullptr;
  return object.find(key);
}

bool readString(const JsonValue& object, std::string_view key, std::string& out,
                std::string& err, const std::string& where) {
  const JsonValue* v = member(object, key);
  if (v == nullptr || !v->is_string()) {
    err = where + "." + std::string(key) + ": missing or not a string";
    return false;
  }
  out = v->string_value;
  return true;
}

bool readU64(const JsonValue& object, std::string_view key, uint64_t& out,
             std::string& err, const std::string& where) {
  const JsonValue* v = member(object, key);
  if (v == nullptr || !v->is_number()) {
    err = where + "." + std::string(key) + ": missing or not a number";
    return false;
  }
  const double d = v->number_value;
  if (!std::isfinite(d) || d < 0.0 || std::floor(d) != d ||
      d > static_cast<double>(std::numeric_limits<uint64_t>::max() / 2)) {
    err = where + "." + std::string(key) + ": not a non-negative integer";
    return false;
  }
  out = static_cast<uint64_t>(d);
  return true;
}

bool readU32(const JsonValue& object, std::string_view key, uint32_t& out,
             std::string& err, const std::string& where) {
  uint64_t v = 0;
  if (!readU64(object, key, v, err, where)) return false;
  if (v > std::numeric_limits<uint32_t>::max()) {
    err = where + "." + std::string(key) + ": exceeds uint32";
    return false;
  }
  out = static_cast<uint32_t>(v);
  return true;
}

bool readBool(const JsonValue& object, std::string_view key, bool& out,
              std::string& err, const std::string& where) {
  const JsonValue* v = member(object, key);
  if (v == nullptr || !v->is_bool()) {
    err = where + "." + std::string(key) + ": missing or not a boolean";
    return false;
  }
  out = v->bool_value;
  return true;
}

bool isHex64(std::string_view s) {
  if (s.size() != 64) return false;
  for (char c : s) {
    const bool digit = c >= '0' && c <= '9';
    const bool lower = c >= 'a' && c <= 'f';
    if (!digit && !lower) return false;
  }
  return true;
}

bool readCountMap(const JsonValue* v, std::map<std::string, uint64_t>& out,
                  std::string& err, const std::string& where) {
  if (v == nullptr || !v->is_object()) {
    err = where + ": missing or not an object";
    return false;
  }
  for (const auto& kv : v->object_items) {
    if (!kv.second.is_number() || kv.second.number_value < 0.0 ||
        std::floor(kv.second.number_value) != kv.second.number_value) {
      err = where + "." + kv.first + ": not a non-negative integer";
      return false;
    }
    out[kv.first] = static_cast<uint64_t>(kv.second.number_value);
  }
  return true;
}

bool mapEquals(const std::map<std::string, uint64_t>& a,
               const std::map<std::string, uint64_t>& b) {
  if (a.size() != b.size()) return false;
  for (const auto& kv : a) {
    const auto it = b.find(kv.first);
    if (it == b.end() || it->second != kv.second) return false;
  }
  return true;
}

std::string expectedBusForCategory(std::string_view category) {
  if (category == "bgm") return "BGM";
  if (category == "se" || category == "me") return "SFX";
  if (category == "voice") return "Voice";
  return std::string();
}

} // namespace

std::string audioRegistryPathForAssetId(std::string_view assetId) {
  std::string out;
  out.reserve(6 + assetId.size());
  out.append("audio/");
  for (char c : assetId) {
    if (c >= 'A' && c <= 'Z') {
      out.push_back(static_cast<char>(c - 'A' + 'a'));
    } else {
      out.push_back(c);
    }
  }
  return out;
}

void AudioCatalog::clear() noexcept {
  loaded_ = false;
  entries_.clear();
  pathToAssetId_.clear();
  summary_ = AudioCatalogSummary{};
  fragmentSha256_.clear();
  manifestSha256_.clear();
}

bool AudioCatalog::loadFromFile(const std::string& path, std::string* error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return setError(error, "audio catalog: cannot open '" + path + "'");
  }
  std::ostringstream ss;
  ss << in.rdbuf();
  if (!in.good() && !in.eof()) {
    return setError(error, "audio catalog: read error on '" + path + "'");
  }
  return loadFromJson(ss.str(), error);
}

bool AudioCatalog::loadFromJson(std::string_view json, std::string* error) {
  if (error != nullptr) error->clear();
  JsonValue root;
  try {
    root = dg::text::parse_json(json, "<audio_catalog>");
  } catch (const std::exception& ex) {
    return setError(error, std::string("audio catalog JSON: ") + ex.what());
  }
  if (!root.is_object()) {
    return setError(error, "audio catalog: root must be an object");
  }

  std::string err;
  std::string schema;
  if (!readString(root, "schema", schema, err, "catalog")) return setError(error, err);
  if (schema != kSchema) {
    return setError(error, "audio catalog: unsupported schema '" + schema +
                               "' (expected '" + std::string(kSchema) + "')");
  }

  const JsonValue* sources = member(root, "sources");
  if (sources == nullptr || !sources->is_object()) {
    return setError(error, "audio catalog: missing object 'sources'");
  }
  const JsonValue* frag = member(*sources, "audio_fragment");
  const JsonValue* man = member(*sources, "cue_manifest");
  if (frag == nullptr || !frag->is_object() || man == nullptr || !man->is_object()) {
    return setError(error, "audio catalog: sources.audio_fragment / cue_manifest missing");
  }
  std::string fragSha, manSha;
  if (!readString(*frag, "sha256", fragSha, err, "sources.audio_fragment")) {
    return setError(error, err);
  }
  if (!readString(*man, "sha256", manSha, err, "sources.cue_manifest")) {
    return setError(error, err);
  }
  if (!isHex64(fragSha) || !isHex64(manSha)) {
    return setError(error, "audio catalog: source sha256 must be 64 lowercase hex chars");
  }

  const JsonValue* entriesValue = member(root, "entries");
  if (entriesValue == nullptr || !entriesValue->is_array() || entriesValue->array_items.empty()) {
    return setError(error, "audio catalog: missing/empty 'entries' array");
  }

  std::map<std::string, AudioCatalogEntry> entries;
  std::map<std::string, std::string> pathToId;
  AudioCatalogSummary computed;

  for (size_t i = 0; i < entriesValue->array_items.size(); ++i) {
    const JsonValue& ev = entriesValue->array_items[i];
    const std::string where = "entries[" + std::to_string(i) + "]";
    if (!ev.is_object()) return setError(error, where + ": not an object");

    AudioCatalogEntry e;
    if (!readString(ev, "asset_id", e.assetId, err, where) ||
        !readString(ev, "registry_path", e.registryPath, err, where) ||
        !readString(ev, "category", e.category, err, where) ||
        !readString(ev, "bus", e.bus, err, where) ||
        !readString(ev, "residency", e.residency, err, where) ||
        !readString(ev, "format", e.format, err, where) ||
        !readString(ev, "codec", e.codec, err, where) ||
        !readString(ev, "sha256", e.sha256, err, where) ||
        !readString(ev, "priority_label", e.priorityLabel, err, where) ||
        !readU64(ev, "raw_size", e.rawSize, err, where) ||
        !readU32(ev, "priority", e.priority, err, where) ||
        !readBool(ev, "loop", e.loop, err, where)) {
      return setError(error, err);
    }

    if (e.assetId.empty()) return setError(error, where + ": empty asset_id");
    if (e.category != "bgm" && e.category != "se" && e.category != "me" &&
        e.category != "voice") {
      return setError(error, where + ": unsupported category '" + e.category + "'");
    }
    if (e.assetId.compare(0, e.category.size() + 1, e.category + "/") != 0 ||
        e.assetId.size() <= e.category.size() + 1) {
      return setError(error, where + ": asset_id '" + e.assetId +
                                 "' does not match category '" + e.category + "'");
    }
    if (e.bus != expectedBusForCategory(e.category)) {
      return setError(error, where + ": bus '" + e.bus + "' invalid for category '" +
                                 e.category + "'");
    }
    if (e.registryPath != audioRegistryPathForAssetId(e.assetId)) {
      return setError(error, where + ": registry_path '" + e.registryPath +
                                 "' is not canonical (expected '" +
                                 audioRegistryPathForAssetId(e.assetId) + "')");
    }
    if (e.residency != "ondemand" && e.residency != "stream") {
      return setError(error, where + ": unsupported residency '" + e.residency + "'");
    }
    if (e.format != "pcm_s16le" || e.codec != "none") {
      return setError(error, where + ": only pcm_s16le/none is supported (got '" +
                                 e.format + "'/'" + e.codec + "')");
    }
    if (!isHex64(e.sha256)) {
      return setError(error, where + ": sha256 must be 64 lowercase hex chars");
    }
    if (e.priorityLabel != "P0" && e.priorityLabel != "P1" &&
        e.priorityLabel != "P2" && e.priorityLabel != "P3") {
      return setError(error, where + ": invalid priority_label '" + e.priorityLabel + "'");
    }
    if (e.rawSize == 0) return setError(error, where + ": raw_size must be > 0");

    const JsonValue* meta = member(ev, "meta");
    if (meta == nullptr || !meta->is_object()) {
      return setError(error, where + ".meta: missing or not an object");
    }
    uint64_t channels64 = 0;
    if (!readU32(*meta, "sample_rate", e.meta.sampleRate, err, where + ".meta") ||
        !readU64(*meta, "channels", channels64, err, where + ".meta") ||
        !readString(*meta, "sample_format", e.meta.sampleFormat, err, where + ".meta") ||
        !readU64(*meta, "duration_ms", e.meta.durationMs, err, where + ".meta") ||
        !readBool(*meta, "loop", e.meta.loop, err, where + ".meta")) {
      return setError(error, err);
    }
    if (e.meta.sampleRate < 8000 || e.meta.sampleRate > 192000) {
      return setError(error, where + ".meta.sample_rate out of range (8000..192000)");
    }
    if (channels64 != 1 && channels64 != 2) {
      return setError(error, where + ".meta.channels: runtime supports 1 or 2 channels");
    }
    e.meta.channels = static_cast<uint16_t>(channels64);
    if (e.meta.sampleFormat != "s16le") {
      return setError(error, where + ".meta.sample_format: expected 's16le'");
    }
    if (e.meta.durationMs < 1) {
      return setError(error, where + ".meta.duration_ms must be >= 1");
    }
    if (e.meta.loop != e.loop) {
      return setError(error, where + ": loop flag disagrees with meta.loop");
    }

    const uint64_t frameBytes = static_cast<uint64_t>(e.meta.channels) * 2ull;
    if (e.rawSize % frameBytes != 0) {
      return setError(error, where + ": raw_size " + std::to_string(e.rawSize) +
                                 " is not frame aligned");
    }
    if (e.residency == "stream") {
      if (!readU32(ev, "chunk_size", e.chunkSize, err, where)) {
        return setError(error, err);
      }
      if (e.chunkSize == 0 || e.chunkSize % frameBytes != 0) {
        return setError(error, where + ": stream chunk_size must be > 0 and frame aligned");
      }
      e.hasChunkSize = true;
      computed.stream += 1;
      computed.rawBytesStream += e.rawSize;
    } else {
      if (member(ev, "chunk_size") != nullptr) {
        return setError(error, where + ": ondemand entry must not carry chunk_size");
      }
      e.hasChunkSize = false;
      computed.ondemand += 1;
      computed.rawBytesOnDemand += e.rawSize;
    }

    if (entries.find(e.assetId) != entries.end()) {
      return setError(error, where + ": duplicate asset_id '" + e.assetId + "'");
    }
    if (pathToId.find(e.registryPath) != pathToId.end()) {
      return setError(error, where + ": duplicate registry_path '" + e.registryPath + "'");
    }

    computed.entries += 1;
    if (e.loop) computed.loopAssets += 1;
    computed.rawBytesTotal += e.rawSize;
    computed.byCategory[e.category] += 1;
    computed.byPriorityLabel[e.priorityLabel] += 1;
    computed.byChannels[std::to_string(e.meta.channels)] += 1;
    computed.bySampleRate[std::to_string(e.meta.sampleRate)] += 1;

    pathToId.emplace(e.registryPath, e.assetId);
    entries.emplace(e.assetId, std::move(e));
  }

  // ---- summary consistency check
  const JsonValue* summaryValue = member(root, "summary");
  if (summaryValue == nullptr || !summaryValue->is_object()) {
    return setError(error, "audio catalog: missing object 'summary'");
  }
  AudioCatalogSummary declared;
  uint32_t frameBytes = 0;
  if (!readU64(*summaryValue, "entries", declared.entries, err, "summary") ||
      !readU64(*summaryValue, "ondemand", declared.ondemand, err, "summary") ||
      !readU64(*summaryValue, "stream", declared.stream, err, "summary") ||
      !readU64(*summaryValue, "loop_assets", declared.loopAssets, err, "summary") ||
      !readU64(*summaryValue, "raw_bytes_total", declared.rawBytesTotal, err, "summary") ||
      !readU64(*summaryValue, "raw_bytes_ondemand", declared.rawBytesOnDemand, err, "summary") ||
      !readU64(*summaryValue, "raw_bytes_stream", declared.rawBytesStream, err, "summary") ||
      !readU32(*summaryValue, "frame_bytes", frameBytes, err, "summary") ||
      !readCountMap(member(*summaryValue, "by_category"), declared.byCategory, err,
                    "summary.by_category") ||
      !readCountMap(member(*summaryValue, "by_priority_label"), declared.byPriorityLabel, err,
                    "summary.by_priority_label") ||
      !readCountMap(member(*summaryValue, "by_channels"), declared.byChannels, err,
                    "summary.by_channels") ||
      !readCountMap(member(*summaryValue, "by_sample_rate"), declared.bySampleRate, err,
                    "summary.by_sample_rate")) {
    return setError(error, err);
  }
  if (frameBytes != 2) {
    return setError(error, "audio catalog: summary.frame_bytes must be 2");
  }
  if (declared.entries != computed.entries || declared.ondemand != computed.ondemand ||
      declared.stream != computed.stream || declared.loopAssets != computed.loopAssets ||
      declared.rawBytesTotal != computed.rawBytesTotal ||
      declared.rawBytesOnDemand != computed.rawBytesOnDemand ||
      declared.rawBytesStream != computed.rawBytesStream ||
      !mapEquals(declared.byCategory, computed.byCategory) ||
      !mapEquals(declared.byPriorityLabel, computed.byPriorityLabel) ||
      !mapEquals(declared.byChannels, computed.byChannels) ||
      !mapEquals(declared.bySampleRate, computed.bySampleRate)) {
    return setError(error, "audio catalog: summary counts do not match entries");
  }

  loaded_ = true;
  entries_ = std::move(entries);
  pathToAssetId_ = std::move(pathToId);
  summary_ = computed;
  fragmentSha256_ = fragSha;
  manifestSha256_ = manSha;
  return true;
}

const AudioCatalogEntry* AudioCatalog::find(std::string_view assetId) const noexcept {
  const auto it = entries_.find(std::string(assetId));
  return it == entries_.end() ? nullptr : &it->second;
}

const AudioCatalogEntry* AudioCatalog::findByRegistryPath(
    std::string_view registryPath) const noexcept {
  const auto it = pathToAssetId_.find(std::string(registryPath));
  if (it == pathToAssetId_.end()) return nullptr;
  return find(it->second);
}

bool AudioCatalog::validateAgainstManifest(const CueManifest& manifest,
                                           std::string* error) const {
  if (!loaded_) return setError(error, "audio catalog is not loaded");
  const auto& assets = manifest.assets();
  size_t checked = 0;
  for (const auto& kv : assets) {
    const CueAssetInfo& asset = kv.second;
    const AudioCatalogEntry* e = find(asset.id);
    if (e == nullptr) {
      return setError(error, "audio catalog: manifest asset '" + asset.id +
                                 "' has no catalog entry");
    }
    if (e->category != asset.category) {
      return setError(error, "audio catalog: '" + asset.id + "' category '" + e->category +
                                 "' != manifest '" + asset.category + "'");
    }
    if (e->bus != asset.bus) {
      return setError(error, "audio catalog: '" + asset.id + "' bus '" + e->bus +
                                 "' != manifest '" + asset.bus + "'");
    }
    if (e->loop != asset.defaultLoop) {
      return setError(error, "audio catalog: '" + asset.id + "' loop hint disagrees with manifest");
    }
    if (e->registryPath != audioRegistryPathForAssetId(asset.id)) {
      return setError(error, "audio catalog: '" + asset.id + "' has non-canonical registry path");
    }
    ++checked;
  }
  if (checked != entries_.size()) {
    for (const auto& kv : entries_) {
      if (assets.find(kv.first) == assets.end()) {
        return setError(error, "audio catalog: entry '" + kv.first +
                                   "' is not present in the cue manifest");
      }
    }
    return setError(error, "audio catalog: entry count " + std::to_string(entries_.size()) +
                               " != manifest asset count " + std::to_string(assets.size()));
  }
  if (error != nullptr) error->clear();
  return true;
}

} // namespace dg::audio
