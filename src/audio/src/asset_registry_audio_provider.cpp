#include "dg/audio/asset_registry_audio_provider.hpp"

#include <algorithm>
#include <limits>
#include <utility>
#include <vector>

namespace dg::audio {
namespace {

// Rewindable chunked PCM stream over an AssetRegistry stream entry. Reads raw
// s16le chunks through AssetRegistry::stream_chunk_into() into a per-stream
// preallocated buffer (no per-chunk allocation) and converts samples to float.
class RegistryPcmStream final : public AudioStream {
 public:
  RegistryPcmStream(dg::assets::AssetRegistry& registry,
                    const AudioCatalogEntry& entry,
                    std::shared_ptr<AssetRegistryAudioStreamCounters> counters)
      : registry_(registry),
        path_(entry.registryPath),
        sampleRate_(entry.meta.sampleRate),
        channels_(entry.meta.channels),
        totalBytes_(entry.rawSize),
        chunkSize_(entry.chunkSize),
        counters_(std::move(counters)) {
    chunkBuf_.resize(chunkSize_);
    totalChunks_ = static_cast<uint32_t>(
        (totalBytes_ + static_cast<uint64_t>(chunkSize_) - 1) /
        static_cast<uint64_t>(chunkSize_));
  }

  uint32_t sampleRate() const noexcept override { return sampleRate_; }
  uint16_t channels() const noexcept override { return channels_; }

  size_t readFrames(float* dst, size_t frameCount) noexcept override {
    if (dst == nullptr || frameCount == 0 || failed_ || bytesRead_ >= totalBytes_) {
      return 0;
    }
    const size_t frameBytes = static_cast<size_t>(channels_) * 2u;
    size_t written = 0;
    try {
      while (written < frameCount && bytesRead_ < totalBytes_) {
        if (chunkPos_ >= chunkBytes_) {
          if (!loadNextChunk()) {
            failed_ = true;
            break;
          }
        }
        if (chunkPos_ + frameBytes > chunkBytes_ ||
            (chunkBytes_ % frameBytes) != 0) {
          failed_ = true;
          ++counters_->chunkErrors;
          break;
        }
        const uint8_t* p = chunkBuf_.data() + chunkPos_;
        float* out = dst + written * static_cast<size_t>(channels_);
        for (uint16_t c = 0; c < channels_; ++c) {
          const uint16_t raw = static_cast<uint16_t>(p[0]) |
                               (static_cast<uint16_t>(p[1]) << 8);
          out[c] = pcm16ToFloat(static_cast<int16_t>(raw));
          p += 2;
        }
        chunkPos_ += frameBytes;
        bytesRead_ += frameBytes;
        ++written;
      }
    } catch (...) {
      failed_ = true;
      ++counters_->chunkErrors;
    }
    if (written > 0) {
      counters_->framesRead += written;
    }
    return written;
  }

  bool rewind() noexcept override {
    if (totalBytes_ == 0 || chunkSize_ == 0) return false;
    failed_ = false;
    bytesRead_ = 0;
    nextChunk_ = 0;
    chunkPos_ = 0;
    chunkBytes_ = 0;
    ++counters_->rewinds;
    return true;
  }

  bool failed() const noexcept { return failed_; }
  uint64_t bytesRead() const noexcept { return bytesRead_; }

 private:
  bool loadNextChunk() noexcept {
    if (nextChunk_ >= totalChunks_) return false;
    size_t n = 0;
    try {
      const dg::assets::Status st = registry_.stream_chunk_into(
          path_, nextChunk_, chunkBuf_.data(), chunkBuf_.size(), &n);
      if (!st.ok() || n == 0 || n > chunkBuf_.size()) {
        ++counters_->chunkErrors;
        return false;
      }
    } catch (...) {
      ++counters_->chunkErrors;
      return false;
    }
    ++nextChunk_;
    chunkPos_ = 0;
    chunkBytes_ = n;
    ++counters_->chunksLoaded;
    return true;
  }

  dg::assets::AssetRegistry& registry_;
  std::string path_;
  uint32_t sampleRate_ = 0;
  uint16_t channels_ = 0;
  uint64_t totalBytes_ = 0;
  uint32_t chunkSize_ = 0;
  uint32_t totalChunks_ = 0;
  uint32_t nextChunk_ = 0;
  std::vector<uint8_t> chunkBuf_;
  size_t chunkPos_ = 0;
  size_t chunkBytes_ = 0;
  uint64_t bytesRead_ = 0;
  bool failed_ = false;
  std::shared_ptr<AssetRegistryAudioStreamCounters> counters_;
};

} // namespace

AssetRegistryCueAssetProvider::AssetRegistryCueAssetProvider(
    dg::assets::AssetRegistry& registry, const AudioCatalog& catalog,
    Options options)
    : registry_(registry),
      catalog_(catalog),
      options_(options),
      streamCounters_(std::make_shared<AssetRegistryAudioStreamCounters>()) {}

AssetRegistryCueAssetProvider::~AssetRegistryCueAssetProvider() = default;

AssetRegistryCueAssetProvider::ResolveStatus AssetRegistryCueAssetProvider::resolveEntry(
    const std::string& assetId, const AudioCatalogEntry*& catalogEntry,
    const dg::assets::AssetEntry*& registryEntry) {
  catalogEntry = nullptr;
  registryEntry = nullptr;
  const AudioCatalogEntry* cat = catalog_.find(assetId);
  if (cat == nullptr) {
    ++counters_.catalogMisses;
    return ResolveStatus::CatalogMiss;
  }
  if (cat->format != "pcm_s16le" || cat->codec != "none" ||
      cat->meta.sampleFormat != "s16le" || cat->meta.sampleRate == 0 ||
      (cat->meta.channels != 1 && cat->meta.channels != 2)) {
    ++counters_.unsupportedFormats;
    return ResolveStatus::Unsupported;
  }
  const uint64_t frameBytes = static_cast<uint64_t>(cat->meta.channels) * 2ull;
  if (cat->rawSize == 0 || cat->rawSize % frameBytes != 0 ||
      (cat->isStream() && (cat->chunkSize == 0 || cat->chunkSize % frameBytes != 0))) {
    ++counters_.metadataMismatches;
    return ResolveStatus::MetadataMismatch;
  }
  const dg::assets::AssetEntry* reg = registry_.find(cat->registryPath);
  if (reg == nullptr) {
    ++counters_.registryMisses;
    return ResolveStatus::RegistryMiss;
  }
  if (reg->type != dg::assets::AssetCategory::Audio) {
    ++counters_.metadataMismatches;
    return ResolveStatus::MetadataMismatch;
  }
  if (reg->format != "pcm_s16le" || reg->codec != dg::assets::AssetCodec::None ||
      reg->meta.audio.sample_format != "s16le") {
    ++counters_.unsupportedFormats;
    return ResolveStatus::Unsupported;
  }
  if (reg->meta.audio.sample_rate != cat->meta.sampleRate ||
      reg->meta.audio.channels != cat->meta.channels ||
      reg->raw_size != cat->rawSize) {
    ++counters_.metadataMismatches;
    return ResolveStatus::MetadataMismatch;
  }
  if (cat->isStream()) {
    if (reg->residency != dg::assets::AssetResidency::Stream ||
        !reg->has_chunk_size || reg->chunk_size != cat->chunkSize) {
      ++counters_.metadataMismatches;
      return ResolveStatus::MetadataMismatch;
    }
  } else {
    if (reg->residency == dg::assets::AssetResidency::Stream) {
      ++counters_.metadataMismatches;
      return ResolveStatus::MetadataMismatch;
    }
  }
  catalogEntry = cat;
  registryEntry = reg;
  return ResolveStatus::Ok;
}

std::shared_ptr<const AudioClip> AssetRegistryCueAssetProvider::decodeBytes(
    const AudioCatalogEntry& entry, const uint8_t* data, size_t size) {
  if (data == nullptr || size == 0 || size != entry.rawSize || (size % 2) != 0) {
    ++counters_.decodeErrors;
    return nullptr;
  }
  const size_t sampleCount = size / 2;
  try {
    std::vector<float> samples(sampleCount);
    for (size_t i = 0; i < sampleCount; ++i) {
      const uint16_t raw = static_cast<uint16_t>(data[i * 2]) |
                           (static_cast<uint16_t>(data[i * 2 + 1]) << 8);
      samples[i] = pcm16ToFloat(static_cast<int16_t>(raw));
    }
    return std::make_shared<AudioClip>(std::move(samples), entry.meta.sampleRate,
                                       entry.meta.channels);
  } catch (...) {
    ++counters_.decodeErrors;
    return nullptr;
  }
}

std::shared_ptr<const AudioClip>
AssetRegistryCueAssetProvider::decodeStreamEntryToClip(const AudioCatalogEntry& entry) {
  try {
    auto stream = std::make_shared<RegistryPcmStream>(registry_, entry, streamCounters_);
    const uint64_t frames64 = entry.frameCount();
    if (frames64 == 0 ||
        frames64 > static_cast<uint64_t>(std::numeric_limits<size_t>::max() /
                                         entry.meta.channels)) {
      ++counters_.decodeErrors;
      return nullptr;
    }
    const size_t frames = static_cast<size_t>(frames64);
    std::vector<float> samples(frames * static_cast<size_t>(entry.meta.channels));
    const size_t got = stream->readFrames(samples.data(), frames);
    if (got != frames) {
      ++counters_.decodeErrors;
      return nullptr;
    }
    return std::make_shared<AudioClip>(std::move(samples), entry.meta.sampleRate,
                                       entry.meta.channels);
  } catch (...) {
    ++counters_.decodeErrors;
    return nullptr;
  }
}

std::shared_ptr<const AudioClip> AssetRegistryCueAssetProvider::loadClipForEntry(
    const AudioCatalogEntry& entry) {
  const auto cacheIt = cache_.find(entry.assetId);
  if (cacheIt != cache_.end()) {
    touchCache(entry.assetId);
    ++counters_.cacheHits;
    return cacheIt->second.clip;
  }
  ++counters_.cacheMisses;

  std::shared_ptr<const AudioClip> clip;
  if (entry.isStream()) {
    clip = decodeStreamEntryToClip(entry);
  } else {
    dg::assets::AudioAsset asset;
    const dg::assets::Status st = registry_.load_audio(entry.registryPath, asset);
    if (!st.ok() || !asset.bytes) {
      // Unavailable pack, cache limit, hash mismatch or malformed payload.
      ++counters_.decodeErrors;
      return nullptr;
    }
    clip = decodeBytes(entry, asset.bytes->data(), asset.bytes->size());
  }
  if (!clip) return nullptr;
  ++counters_.clipsLoaded;
  insertIntoCache(entry.assetId, clip);
  return clip;
}

std::shared_ptr<const AudioClip> AssetRegistryCueAssetProvider::loadClip(
    const std::string& assetId) {
  ++counters_.clipRequests;
  const AudioCatalogEntry* cat = nullptr;
  const dg::assets::AssetEntry* reg = nullptr;
  if (resolveEntry(assetId, cat, reg) != ResolveStatus::Ok) return nullptr;
  return loadClipForEntry(*cat);
}

std::shared_ptr<AudioStream> AssetRegistryCueAssetProvider::openStream(
    const std::string& assetId) {
  ++counters_.streamRequests;
  const AudioCatalogEntry* cat = nullptr;
  const dg::assets::AssetEntry* reg = nullptr;
  if (resolveEntry(assetId, cat, reg) != ResolveStatus::Ok) return nullptr;

  if (cat->isStream()) {
    try {
      std::shared_ptr<RegistryPcmStream> stream =
          std::make_shared<RegistryPcmStream>(registry_, *cat, streamCounters_);
      ++counters_.streamsOpened;
      return stream;
    } catch (...) {
      ++counters_.decodeErrors;
      return nullptr;
    }
  }

  std::shared_ptr<const AudioClip> clip = loadClipForEntry(*cat);
  if (!clip) return nullptr;
  try {
    std::shared_ptr<AudioStream> stream = std::make_shared<MemoryAudioStream>(clip);
    ++counters_.streamsOpened;
    return stream;
  } catch (...) {
    ++counters_.decodeErrors;
    return nullptr;
  }
}

bool AssetRegistryCueAssetProvider::preloadClip(const std::string& assetId) {
  ++counters_.preloadRequests;
  const std::shared_ptr<const AudioClip> clip = loadClip(assetId);
  if (!clip) {
    ++counters_.preloadFailures;
    return false;
  }
  return true;
}

void AssetRegistryCueAssetProvider::clearCache() noexcept {
  lru_.clear();
  cache_.clear();
  cacheBytes_ = 0;
}

void AssetRegistryCueAssetProvider::touchCache(const std::string& assetId) {
  const auto it = cache_.find(assetId);
  if (it == cache_.end()) return;
  if (it->second.lruIt != lru_.begin()) {
    lru_.splice(lru_.begin(), lru_, it->second.lruIt);
    it->second.lruIt = lru_.begin();
  }
}

void AssetRegistryCueAssetProvider::evictLeastRecent() {
  if (lru_.empty()) return;
  const std::string victim = lru_.back();
  lru_.pop_back();
  const auto it = cache_.find(victim);
  if (it == cache_.end()) return;
  if (cacheBytes_ >= it->second.bytes) {
    cacheBytes_ -= it->second.bytes;
  } else {
    cacheBytes_ = 0;
  }
  cache_.erase(it);
  ++counters_.cacheEvictions;
}

void AssetRegistryCueAssetProvider::insertIntoCache(
    const std::string& assetId, std::shared_ptr<const AudioClip> clip) {
  if (!clip || options_.maxCachedClips == 0 || options_.maxCachedClipBytes == 0) {
    return;
  }
  const size_t clipBytes = clip->sampleCount() * sizeof(float);
  if (clipBytes > options_.maxCachedClipBytes) {
    return;
  }
  if (cache_.find(assetId) != cache_.end()) return;
  while (!lru_.empty() &&
         (cache_.size() >= options_.maxCachedClips ||
          cacheBytes_ + clipBytes > options_.maxCachedClipBytes)) {
    evictLeastRecent();
  }
  lru_.push_front(assetId);
  cache_.emplace(assetId, CacheNode{clip, clipBytes, lru_.begin()});
  cacheBytes_ += clipBytes;
}

AssetRegistryAudioProviderStats AssetRegistryCueAssetProvider::stats() const {
  AssetRegistryAudioProviderStats out = counters_;
  if (streamCounters_) {
    out.streamChunkErrors = streamCounters_->chunkErrors;
    out.streamRewinds = streamCounters_->rewinds;
    out.streamFramesRead = streamCounters_->framesRead;
    out.streamChunksLoaded = streamCounters_->chunksLoaded;
  }
  out.cacheEntries = cache_.size();
  out.cacheBytes = cacheBytes_;
  return out;
}

} // namespace dg::audio
