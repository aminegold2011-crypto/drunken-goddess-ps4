#pragma once

#include "dg/audio/cue_manifest.hpp"

#include <cstdint>
#include <map>
#include <string>
#include <string_view>

namespace dg::audio {

// Runtime audio catalog (task r20). Maps every playable cue asset ID
// ("se/ClickButton") from the g05 cue manifest to its x02 AssetRegistry logical
// path ("audio/se/clickbutton") and converted PCM s16le metadata. Generated
// deterministically by tools/audio/build_audio_catalog.py from
// analysis/audio/audio_fragment.json + data/audio/audio_cue_manifest.json.
//
// The catalog is pure metadata (no audio bytes). AudioCatalog validates the
// schema, per-entry invariants (pcm_s16le, frame-aligned raw_size, chunk_size
// only for stream entries, canonical registry path) and summary counts.

struct AudioCatalogMeta {
  uint32_t sampleRate = 0;
  uint16_t channels = 0;
  std::string sampleFormat; // "s16le"
  uint64_t durationMs = 0;
  bool loop = false;
};

struct AudioCatalogEntry {
  std::string assetId;       // g05 ID, e.g. "se/ClickButton"
  std::string registryPath;  // x02 path, e.g. "audio/se/clickbutton"
  std::string category;      // bgm | se | me | voice
  std::string bus;           // BGM | SFX | Voice
  std::string residency;     // "ondemand" | "stream"
  std::string format;        // "pcm_s16le"
  std::string codec;         // "none"
  uint64_t rawSize = 0;      // bytes of s16le PCM
  std::string sha256;        // x02 raw payload hash (metadata only)
  uint32_t priority = 0;     // x02 pack/load priority
  std::string priorityLabel; // g05 P0..P3
  bool loop = false;
  AudioCatalogMeta meta;
  bool hasChunkSize = false;
  uint32_t chunkSize = 0;

  bool isStream() const noexcept { return residency == "stream"; }
  bool isOnDemand() const noexcept { return residency == "ondemand"; }
  uint64_t frameCount() const noexcept {
    return meta.channels == 0 ? 0 : rawSize / (static_cast<uint64_t>(meta.channels) * 2ull);
  }
};

struct AudioCatalogSummary {
  uint64_t entries = 0;
  uint64_t ondemand = 0;
  uint64_t stream = 0;
  uint64_t loopAssets = 0;
  uint64_t rawBytesTotal = 0;
  uint64_t rawBytesOnDemand = 0;
  uint64_t rawBytesStream = 0;
  std::map<std::string, uint64_t> byCategory;
  std::map<std::string, uint64_t> byPriorityLabel;
  std::map<std::string, uint64_t> byChannels;
  std::map<std::string, uint64_t> bySampleRate;
};

// Canonical x02 registry path for a g05 asset ID: "audio/" + ASCII-lowercased ID.
std::string audioRegistryPathForAssetId(std::string_view assetId);

class AudioCatalog {
 public:
  static constexpr const char* kSchema = "dgps4.audio_catalog/v1";

  AudioCatalog() = default;

  // Parse a catalog file or JSON text. Returns false and fills *error on I/O,
  // syntax, schema or integrity failures (object left unchanged on failure).
  bool loadFromFile(const std::string& path, std::string* error = nullptr);
  bool loadFromJson(std::string_view json, std::string* error = nullptr);

  void clear() noexcept;
  bool loaded() const noexcept { return loaded_; }
  bool empty() const noexcept { return entries_.empty(); }
  size_t size() const noexcept { return entries_.size(); }

  // Lookups; returned pointers stay valid while the catalog is unchanged.
  const AudioCatalogEntry* find(std::string_view assetId) const noexcept;
  const AudioCatalogEntry* findByRegistryPath(std::string_view registryPath) const noexcept;

  const std::map<std::string, AudioCatalogEntry>& entries() const noexcept { return entries_; }
  const AudioCatalogSummary& summary() const noexcept { return summary_; }
  const std::string& fragmentSha256() const noexcept { return fragmentSha256_; }
  const std::string& manifestSha256() const noexcept { return manifestSha256_; }

  // Verifies that the catalog covers every playable asset of `manifest` with
  // matching category, bus, loop hint and canonical registry path, and that
  // no catalog entry references an asset absent from the manifest. Returns
  // false with a descriptive *error on the first inconsistency.
  bool validateAgainstManifest(const CueManifest& manifest,
                               std::string* error = nullptr) const;

 private:
  bool loaded_ = false;
  std::map<std::string, AudioCatalogEntry> entries_;
  std::map<std::string, std::string> pathToAssetId_;
  AudioCatalogSummary summary_;
  std::string fragmentSha256_;
  std::string manifestSha256_;
};

} // namespace dg::audio
