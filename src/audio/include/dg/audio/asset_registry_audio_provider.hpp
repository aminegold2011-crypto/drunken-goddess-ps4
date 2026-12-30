#pragma once

#include "assets/asset_registry.h"
#include "dg/audio/audio_catalog.hpp"
#include "dg/audio/cue_controller.hpp"

#include <cstddef>
#include <cstdint>
#include <list>
#include <map>
#include <memory>
#include <string>

namespace dg::audio {

struct AssetRegistryAudioProviderOptions {
  // Bounded LRU cache for decoded clips (shared by loadClip / ondemand
  // openStream / preloadClip). Set either limit to 0 to disable caching.
  // openStream() never fully caches a stream entry; each call returns a new
  // chunked RegistryPcmStream. loadClip()/preloadClip() on a stream entry
  // (needed for stream-resident voice assets) assembles and caches the clip.
  size_t maxCachedClips = 128;
  size_t maxCachedClipBytes = 64ull * 1024ull * 1024ull;
};

struct AssetRegistryAudioProviderStats {
  uint64_t clipRequests = 0;        // loadClip() calls
  uint64_t streamRequests = 0;      // openStream() calls
  uint64_t catalogMisses = 0;       // asset ID absent from AudioCatalog
  uint64_t registryMisses = 0;      // catalog path absent from AssetRegistry
  uint64_t metadataMismatches = 0;  // catalog <-> registry metadata disagree
  uint64_t unsupportedFormats = 0;  // not pcm_s16le / not s16le / >2 channels
  uint64_t decodeErrors = 0;        // malformed payload, short read or alloc failure
  uint64_t clipsLoaded = 0;         // decoded AudioClip objects (cache fills)
  uint64_t streamsOpened = 0;       // successful openStream() results
  uint64_t cacheHits = 0;
  uint64_t cacheMisses = 0;
  uint64_t cacheEvictions = 0;
  uint64_t preloadRequests = 0;
  uint64_t preloadFailures = 0;
  uint64_t streamChunkErrors = 0;   // AssetRegistry chunk read failures
  uint64_t streamRewinds = 0;
  uint64_t streamFramesRead = 0;
  uint64_t streamChunksLoaded = 0;
  // Missing-asset requests that could not be attributed to any classified
  // cause above. Every failure path below returns through a classified bucket,
  // so this stays 0; it is exposed as a diagnostic/regression guard.
  uint64_t unexplainedMissing = 0;
  // Gauges.
  size_t cacheEntries = 0;
  size_t cacheBytes = 0;
};

struct AssetRegistryAudioStreamCounters {
  uint64_t chunkErrors = 0;
  uint64_t rewinds = 0;
  uint64_t framesRead = 0;
  uint64_t chunksLoaded = 0;
};

// CueAssetProvider implementation backed by the x12 AssetRegistry and the r20
// AudioCatalog (x02/G05 join):
//   * loadClip(assetId) decodes pcm_s16le payloads to an AudioClip at the
//     source sample rate (Mixer resamples to 48 kHz). Both ondemand entries
//     (AssetRegistry::load_audio) and stream entries (chunk assembly through
//     AssetRegistry::stream_chunk_into; needed because CueController voices use
//     loadClip even for the 42 stream-resident voice assets) are supported.
//   * openStream(assetId) returns a rewindable chunked RegistryPcmStream for
//     stream entries (no full-clip allocation) and a MemoryAudioStream over the
//     cached clip for ondemand entries.
//   * Missing catalog/registry entries, metadata mismatches, unsupported
//     formats and payload errors all return nullptr (CueController maps this to
//     CueStatus::AssetUnavailable) and increment the matching stats counter.
//
// Threading: single-threaded / not thread-safe, matching CueController, Mixer
// and AssetRegistry's cache contract. Cache misses allocate; use preloadClip()
// on the control thread while rendering is quiescent to warm the cache before
// real-time playback. The registry and catalog must outlive the provider;
// returned streams reference the registry.
class AssetRegistryCueAssetProvider final : public CueAssetProvider {
 public:
  using Options = AssetRegistryAudioProviderOptions;

  // AssetRegistry::load_audio()/stream_chunk_into() mutate cache/stats, so the
  // provider holds a non-const registry reference owned by the caller.
  AssetRegistryCueAssetProvider(dg::assets::AssetRegistry& registry,
                                const AudioCatalog& catalog, Options options = {});
  ~AssetRegistryCueAssetProvider() override;

  AssetRegistryCueAssetProvider(const AssetRegistryCueAssetProvider&) = delete;
  AssetRegistryCueAssetProvider& operator=(const AssetRegistryCueAssetProvider&) = delete;
  AssetRegistryCueAssetProvider(AssetRegistryCueAssetProvider&&) = delete;
  AssetRegistryCueAssetProvider& operator=(AssetRegistryCueAssetProvider&&) = delete;

  std::shared_ptr<const AudioClip> loadClip(const std::string& assetId) override;
  std::shared_ptr<AudioStream> openStream(const std::string& assetId) override;

  // Warm the decoded clip cache for assetId (control thread, render quiescent).
  bool preloadClip(const std::string& assetId);
  void clearCache() noexcept;

  AssetRegistryAudioProviderStats stats() const;
  const Options& options() const noexcept { return options_; }
  const AudioCatalog& catalog() const noexcept { return catalog_; }
  const dg::assets::AssetRegistry& registry() const noexcept { return registry_; }

 private:
  struct CacheNode {
    std::shared_ptr<const AudioClip> clip;
    size_t bytes = 0;
    std::list<std::string>::iterator lruIt;
  };

  enum class ResolveStatus : uint8_t {
    Ok = 0,
    CatalogMiss,
    RegistryMiss,
    Unsupported,
    MetadataMismatch,
  };

  ResolveStatus resolveEntry(const std::string& assetId,
                             const AudioCatalogEntry*& catalogEntry,
                             const dg::assets::AssetEntry*& registryEntry);
  std::shared_ptr<const AudioClip> loadClipForEntry(const AudioCatalogEntry& entry);
  std::shared_ptr<const AudioClip> decodeStreamEntryToClip(const AudioCatalogEntry& entry);
  std::shared_ptr<const AudioClip> decodeBytes(const AudioCatalogEntry& entry,
                                               const uint8_t* data, size_t size);
  void insertIntoCache(const std::string& assetId, std::shared_ptr<const AudioClip> clip);
  void touchCache(const std::string& assetId);
  void evictLeastRecent();

  dg::assets::AssetRegistry& registry_; 
  const AudioCatalog& catalog_;
  Options options_;
  mutable AssetRegistryAudioProviderStats counters_;
  std::shared_ptr<AssetRegistryAudioStreamCounters> streamCounters_;

  std::list<std::string> lru_;  // front = most recently used
  std::map<std::string, CacheNode> cache_;
  size_t cacheBytes_ = 0;
};

} // namespace dg::audio
