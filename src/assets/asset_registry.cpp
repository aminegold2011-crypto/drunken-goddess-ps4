// asset_registry.cpp - Runtime asset registry implementation (task r10).
#include "assets/asset_registry.h"

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <limits>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "asset_manifest_internal.h"
#include "sha256.h"

namespace dg::assets {
namespace {

std::string NormalizeRoot(std::string root) {
  while (root.size() > 1 && (root.back() == '/' || root.back() == '\\')) {
    if (root.size() == 3 && root[1] == ':') break;  // keep "C:/" or "C:\"
    root.pop_back();
  }
  return root;
}

std::string JoinPath(const std::string& root, const std::string& relative) {
  if (relative.empty()) return root;
  if (root.empty()) return relative;
  const char back = root.back();
  if (back == '/' || back == '\\') return root + relative;
  return root + "/" + relative;
}

std::string DefaultRootForTarget() {
#if defined(__ORBIS__) || defined(__PS4__) || defined(DG_TARGET_PS4)
  return kManifestPs4AssetRoot;
#else
  return kManifestHostDefaultRoot;
#endif
}

std::optional<std::string> GetEnvValue(const char* name) {
#if defined(_MSC_VER)
  char* value = nullptr;
  size_t length = 0;
  if (_dupenv_s(&value, &length, name) != 0 || value == nullptr) {
    return std::nullopt;
  }
  std::string result(value);
  std::free(value);
  return result;
#else
  const char* value = std::getenv(name);
  if (value == nullptr) return std::nullopt;
  return std::string(value);
#endif
}

Status ReadFileBytes(const std::string& path, std::vector<uint8_t>& out) {
  std::ifstream in(path, std::ios::binary | std::ios::ate);
  if (!in) {
    return Status::Error(ErrorCode::IoError, "cannot open '" + path + "'");
  }
  const std::streampos end_pos = in.tellg();
  if (end_pos < 0) {
    return Status::Error(ErrorCode::IoError,
                         "cannot determine size of '" + path + "'");
  }
  const uint64_t file_size = static_cast<uint64_t>(end_pos);
  if (file_size > static_cast<uint64_t>(
                      std::numeric_limits<std::streamsize>::max())) {
    return Status::Error(ErrorCode::IoError,
                         "file too large to read: '" + path + "'");
  }
  in.seekg(0, std::ios::beg);
  if (!in) {
    return Status::Error(ErrorCode::IoError,
                         "cannot seek in '" + path + "'");
  }
  std::vector<uint8_t> data(static_cast<size_t>(file_size));
  if (!data.empty()) {
    in.read(reinterpret_cast<char*>(data.data()),
            static_cast<std::streamsize>(data.size()));
    if (in.gcount() != static_cast<std::streamsize>(data.size())) {
      return Status::Error(ErrorCode::IoError,
                           "short read from '" + path + "'");
    }
  }
  out = std::move(data);
  return Status::Ok();
}

Status StatFileSize(const std::string& path, uint64_t& size_out) {
  std::ifstream in(path, std::ios::binary | std::ios::ate);
  if (!in) {
    return Status::Error(ErrorCode::IoError, "cannot open '" + path + "'");
  }
  const std::streampos end_pos = in.tellg();
  if (end_pos < 0) {
    return Status::Error(ErrorCode::IoError,
                         "cannot determine size of '" + path + "'");
  }
  size_out = static_cast<uint64_t>(end_pos);
  return Status::Ok();
}

// Stream-hashes a file in fixed-size chunks so whole-pack verification does
// not retain the pack bytes in memory.
Status HashFileSha256(const std::string& path, uint64_t expected_size,
                      std::string& hex_out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return Status::Error(ErrorCode::IoError, "cannot open '" + path + "'");
  }
  detail::Sha256 hasher;
  std::vector<char> buffer(1u << 20);
  uint64_t remaining = expected_size;
  while (remaining > 0) {
    const size_t want = static_cast<size_t>(
        std::min<uint64_t>(remaining, buffer.size()));
    in.read(buffer.data(), static_cast<std::streamsize>(want));
    const std::streamsize got = in.gcount();
    if (got <= 0) {
      return Status::Error(ErrorCode::IoError,
                           "short read from '" + path + "'");
    }
    hasher.update(buffer.data(), static_cast<size_t>(got));
    remaining -= static_cast<uint64_t>(got);
  }
  hex_out = hasher.finish_hex();
  return Status::Ok();
}

}  // namespace

// ---------------------------------------------------------------------------
// Impl
// ---------------------------------------------------------------------------

struct AssetRegistry::Impl {
  struct CacheItem {
    AssetBytes bytes;
    uint64_t last_used = 0;
    size_t size = 0;
    bool pinned = false;
  };

  MountOptions options;
  ManifestInfo info;
  std::vector<PackEntry> packs;
  std::vector<AssetEntry> entries;
  std::map<std::string, uint32_t, std::less<>> index_by_path;
  std::vector<AssetPack> open_packs;
  std::map<std::string, CacheItem, std::less<>> cache;
  uint64_t tick = 0;
  size_t budget = 0;
  CacheStats stats;
  std::string root;
  bool mounted = false;

  const AssetEntry* FindEntry(std::string_view id, uint32_t* idx_out) const {
    const std::optional<std::string> canonical = normalize_path(id);
    if (!canonical) return nullptr;
    const auto it = index_by_path.find(*canonical);
    if (it == index_by_path.end()) return nullptr;
    if (idx_out) *idx_out = it->second;
    return &entries[it->second];
  }

  std::string LoosePath(const AssetEntry& e) const {
    return JoinPath(root, e.path);
  }

  std::string ResourcePath(const AssetEntry& e) const {
    if (e.storage == AssetStorage::Loose) return LoosePath(e);
    if (e.pack_index < 0 ||
        static_cast<size_t>(e.pack_index) >= packs.size()) {
      return std::string();
    }
    return packs[static_cast<size_t>(e.pack_index)].resource_path;
  }

  // Verify a loose file on disk: existence, size == raw_size and optionally
  // SHA-256. Streams file bytes for the hash so large videos are never held in
  // memory.
  Status CheckLooseFile(const AssetEntry& e, bool verify_sha) const {
    const std::string path = LoosePath(e);
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    if (!in) {
      return Status::Error(ErrorCode::IoError,
                           "loose asset '" + e.path + "': cannot open '" +
                               path + "'");
    }
    const std::streampos end_pos = in.tellg();
    if (end_pos < 0) {
      return Status::Error(ErrorCode::IoError,
                           "loose asset '" + e.path +
                               "': cannot determine size of '" + path + "'");
    }
    const uint64_t size = static_cast<uint64_t>(end_pos);
    if (size != e.raw_size) {
      return Status::Error(ErrorCode::SizeMismatch,
                           "loose asset '" + e.path + "': file '" + path +
                               "' is " + std::to_string(size) +
                               " bytes, manifest expects " +
                               std::to_string(e.raw_size));
    }
    if (!verify_sha || !e.has_sha256) return Status::Ok();

    in.seekg(0, std::ios::beg);
    if (!in) {
      return Status::Error(ErrorCode::IoError,
                           "loose asset '" + e.path + "': cannot seek '" +
                               path + "'");
    }
    detail::Sha256 hasher;
    char buffer[16384];
    uint64_t remaining = size;
    while (remaining > 0) {
      const size_t want = static_cast<size_t>(
          std::min<uint64_t>(remaining, sizeof(buffer)));
      in.read(buffer, static_cast<std::streamsize>(want));
      const std::streamsize got = in.gcount();
      if (got <= 0) {
        return Status::Error(ErrorCode::IoError,
                             "loose asset '" + e.path + "': short read from '" +
                                 path + "'");
      }
      hasher.update(buffer, static_cast<size_t>(got));
      remaining -= static_cast<uint64_t>(got);
    }
    if (hasher.finish_hex() != e.sha256) {
      return Status::Error(ErrorCode::ChecksumMismatch,
                           "loose asset '" + e.path + "': SHA-256 mismatch");
    }
    return Status::Ok();
  }

  // Reads the raw (decompressed) payload for `e` from its pack or loose file.
  // CRC/entry-size checks are performed by AssetPack::read; manifest SHA-256
  // verification happens in LoadEntryBytes.
  Status ReadPayload(const AssetEntry& e, std::vector<uint8_t>& out) const {
    if (e.storage == AssetStorage::Pack) {
      if (e.pack_index < 0 ||
          static_cast<size_t>(e.pack_index) >= packs.size()) {
        return Status::Error(ErrorCode::InvalidArgument,
                             "asset '" + e.path + "': invalid pack index");
      }
      const size_t pidx = static_cast<size_t>(e.pack_index);
      const PackEntry& pe = packs[pidx];
      if (!pe.available || !open_packs[pidx].is_open()) {
        return Status::Error(ErrorCode::PackUnavailable,
                             "asset '" + e.path + "': pack '" + pe.id +
                                 "' is unavailable" +
                                 (pe.error.empty() ? "" : ": " + pe.error));
      }
      const AssetInfo* pack_info = open_packs[pidx].find(e.path);
      if (pack_info == nullptr) {
        return Status::Error(ErrorCode::PackCatalogMismatch,
                             "asset '" + e.path + "': entry missing from pack '" +
                                 pe.id + "'");
      }
      return open_packs[pidx].read(*pack_info, out);
    }

    std::vector<uint8_t> data;
    const std::string path = LoosePath(e);
    Status st = ReadFileBytes(path, data);
    if (!st.ok()) {
      return Status::Error(ErrorCode::IoError, "loose asset '" + e.path +
                                                   "': " + st.message);
    }
    if (data.size() != e.raw_size) {
      return Status::Error(ErrorCode::SizeMismatch,
                           "loose asset '" + e.path + "': file '" + path +
                               "' is " + std::to_string(data.size()) +
                               " bytes, manifest expects " +
                               std::to_string(e.raw_size));
    }
    out = std::move(data);
    return Status::Ok();
  }

  bool EvictOne() {
    const CacheItem* best_item = nullptr;
    std::string best_path;
    int best_rank = 0;
    uint32_t best_priority = 0;
    for (const auto& kv : cache) {
      const CacheItem& item = kv.second;
      if (item.pinned) continue;
      const auto it = index_by_path.find(kv.first);
      if (it == index_by_path.end()) continue;
      const AssetEntry& e = entries[it->second];
      int rank = 2;
      if (e.residency == AssetResidency::OnDemand) {
        rank = 0;
      } else if (e.residency == AssetResidency::Preload) {
        rank = 1;
      }
      bool better = false;
      if (best_item == nullptr) {
        better = true;
      } else if (e.priority != best_priority) {
        better = e.priority > best_priority;
      } else if (rank != best_rank) {
        better = rank < best_rank;
      } else if (item.last_used != best_item->last_used) {
        better = item.last_used < best_item->last_used;
      } else {
        better = kv.first < best_path;
      }
      if (better) {
        best_item = &item;
        best_path = kv.first;
        best_rank = rank;
        best_priority = e.priority;
      }
    }
    if (best_item == nullptr) return false;
    const auto it = cache.find(best_path);
    if (it == cache.end()) return false;
    stats.cache_bytes -= it->second.size;
    stats.cache_entries -= 1;
    stats.evictions += 1;
    stats.bytes_evicted += it->second.size;
    cache.erase(it);
    return true;
  }

  // Evicts non-pinned entries (worst-first) until `need` more bytes fit.
  bool EnsureRoom(size_t need) {
    if (budget == 0) return true;
    if (need > budget) return false;
    if (stats.pinned_bytes > budget) return false;
    if (need > budget - stats.pinned_bytes) return false;
    while (stats.cache_bytes + need > budget) {
      if (!EvictOne()) return false;
    }
    return true;
  }

  void TrimToBudget() {
    if (budget == 0) return;
    while (stats.cache_bytes > budget && EvictOne()) {
    }
  }

  Status LoadEntryBytes(uint32_t idx, bool as_dependency, AssetBytes& out) {
    const AssetEntry& e = entries[idx];
    const auto cached = cache.find(e.path);
    if (cached != cache.end()) {
      stats.cache_hits += 1;
      tick += 1;
      cached->second.last_used = tick;
      out = cached->second.bytes;
      return Status::Ok();
    }

    stats.cache_misses += 1;
    std::vector<uint8_t> payload;
    Status st = ReadPayload(e, payload);
    if (!st.ok()) {
      stats.failed_loads += 1;
      return st;
    }
    if (options.verify_entry_sha256 && e.has_sha256) {
      const std::string actual =
          detail::sha256_hex(payload.data(), payload.size());
      if (actual != e.sha256) {
        stats.failed_loads += 1;
        return Status::Error(ErrorCode::ChecksumMismatch,
                             "asset '" + e.path + "': SHA-256 mismatch");
      }
    }

    const size_t payload_size = payload.size();
    if (!EnsureRoom(payload_size)) {
      stats.cache_limit_hits += 1;
      return Status::Error(
          ErrorCode::CacheLimitExceeded,
          "asset '" + e.path + "': payload of " +
              std::to_string(payload_size) +
              " bytes does not fit in cache budget " +
              std::to_string(budget) + " bytes");
    }

    auto owned = std::make_shared<const std::vector<uint8_t>>(
        std::move(payload));
    CacheItem item;
    item.bytes = owned;
    item.size = payload_size;
    item.pinned = (e.residency == AssetResidency::Resident);
    tick += 1;
    item.last_used = tick;
    stats.cache_bytes += payload_size;
    if (item.pinned) stats.pinned_bytes += payload_size;
    stats.cache_entries += 1;
    cache.emplace(e.path, std::move(item));
    stats.loads += 1;
    stats.bytes_read += payload_size;
    if (as_dependency) stats.dependency_loads += 1;
    out = std::move(owned);
    return Status::Ok();
  }

  // Loads the entry after loading its transitive dependencies in
  // dependency-first order. `out` is untouched on failure.
  Status LoadIndex(uint32_t idx, AssetBytes& out) {
    const AssetEntry& target = entries[idx];
    if (target.residency == AssetResidency::Stream) {
      return Status::Error(
          ErrorCode::StreamEntry,
          "asset '" + target.path +
              "' is a stream entry; use stream_chunk() instead of load()");
    }

    std::vector<std::string> order;
    DependencyOrderForIndex(idx, order);
    for (size_t i = 0; i + 1 < order.size(); ++i) {
      const auto it = index_by_path.find(order[i]);
      if (it == index_by_path.end()) {
        return Status::Error(ErrorCode::DependencyFailed,
                             "asset '" + target.path + "': dependency '" +
                                 order[i] + "' is not declared");
      }
      const AssetEntry& dep = entries[it->second];
      if (dep.residency == AssetResidency::Stream) {
        return Status::Error(
            ErrorCode::DependencyFailed,
            "asset '" + target.path + "': dependency '" + dep.path +
                "' is a stream entry and cannot be loaded as a whole");
      }
      AssetBytes dep_bytes;
      Status st = LoadEntryBytes(it->second, true, dep_bytes);
      if (!st.ok()) {
        return Status::Error(ErrorCode::DependencyFailed,
                             "asset '" + target.path + "': dependency '" +
                                 dep.path + "' failed: " + st.message);
      }
    }

    AssetBytes result;
    Status st = LoadEntryBytes(idx, false, result);
    if (!st.ok()) return st;
    out = std::move(result);
    return Status::Ok();
  }

  Status Load(std::string_view id, AssetBytes& out) {
    uint32_t idx = 0;
    const AssetEntry* e = FindEntry(id, &idx);
    if (e == nullptr) {
      return Status::Error(ErrorCode::NotFound,
                           "asset not found: '" + std::string(id) + "'");
    }
    AssetBytes result;
    Status st = LoadIndex(idx, result);
    if (!st.ok()) return st;
    out = std::move(result);
    return Status::Ok();
  }

  void DependencyOrderForIndex(uint32_t root_idx,
                               std::vector<std::string>& out) const {
    out.clear();
    std::vector<uint8_t> state(entries.size(), 0);
    std::vector<std::pair<uint32_t, size_t>> stack;
    state[root_idx] = 1;
    stack.emplace_back(root_idx, 0);
    while (!stack.empty()) {
      const uint32_t u = stack.back().first;
      const AssetEntry& e = entries[u];
      if (stack.back().second < e.deps.size()) {
        const std::string& dep = e.deps[stack.back().second++];
        const auto it = index_by_path.find(dep);
        if (it == index_by_path.end()) continue;
        const uint32_t v = it->second;
        if (state[v] == 0) {
          state[v] = 1;
          stack.emplace_back(v, 0);
        }
      } else {
        out.push_back(e.path);
        state[u] = 2;
        stack.pop_back();
      }
    }
  }

  bool DependencyOrder(std::string_view id, std::vector<std::string>& out) const {
    uint32_t idx = 0;
    const AssetEntry* e = FindEntry(id, &idx);
    if (e == nullptr) return false;
    DependencyOrderForIndex(idx, out);
    return true;
  }

  Status PreloadAll(bool skip_unavailable_packs = false) {
    std::vector<uint32_t> preload_indices;
    for (size_t i = 0; i < entries.size(); ++i) {
      if (entries[i].residency == AssetResidency::Preload) {
        preload_indices.push_back(static_cast<uint32_t>(i));
      }
    }
    std::sort(preload_indices.begin(), preload_indices.end(),
              [this](uint32_t a, uint32_t b) {
                if (entries[a].priority != entries[b].priority) {
                  return entries[a].priority < entries[b].priority;
                }
                return entries[a].path < entries[b].path;
              });
    for (const uint32_t idx : preload_indices) {
      const AssetEntry& e = entries[idx];
      if (skip_unavailable_packs && e.storage == AssetStorage::Pack &&
          e.pack_index >= 0 &&
          static_cast<size_t>(e.pack_index) < packs.size() &&
          !packs[static_cast<size_t>(e.pack_index)].available) {
        continue;
      }
      AssetBytes ignored;
      Status st = LoadIndex(idx, ignored);
      if (!st.ok()) return st;
    }
    return Status::Ok();
  }

  static Status ValidatePackCatalog(size_t pack_idx, const AssetPack& pack,
                                    const std::vector<PackEntry>& pack_list,
                                    const std::vector<AssetEntry>& entry_list);

  static Status Prepare(std::string_view manifest_json,
                        const MountOptions& mount_options,
                        const std::string& asset_root,
                        std::unique_ptr<Impl>& impl_out);

  Status EvictEntry(std::string_view id) {
    uint32_t idx = 0;
    const AssetEntry* e = FindEntry(id, &idx);
    if (e == nullptr) {
      return Status::Error(ErrorCode::NotFound,
                           "asset not found: '" + std::string(id) + "'");
    }
    const auto it = cache.find(e->path);
    if (it == cache.end()) {
      return Status::Error(ErrorCode::NotFound,
                           "asset is not cached: '" + e->path + "'");
    }
    if (it->second.pinned) {
      return Status::Error(ErrorCode::InvalidArgument,
                           "asset '" + e->path +
                               "' is resident and pinned in cache");
    }
    stats.cache_bytes -= it->second.size;
    stats.cache_entries -= 1;
    stats.evictions += 1;
    stats.bytes_evicted += it->second.size;
    cache.erase(it);
    return Status::Ok();
  }

  void ClearCache() {
    for (auto it = cache.begin(); it != cache.end();) {
      if (it->second.pinned) {
        ++it;
        continue;
      }
      stats.cache_bytes -= it->second.size;
      stats.cache_entries -= 1;
      stats.evictions += 1;
      stats.bytes_evicted += it->second.size;
      it = cache.erase(it);
    }
  }

  bool IsCached(std::string_view id) const {
    const AssetEntry* e = FindEntry(id, nullptr);
    if (e == nullptr) return false;
    return cache.find(e->path) != cache.end();
  }

  uint32_t StreamChunkCount(std::string_view id) const {
    const AssetEntry* e = FindEntry(id, nullptr);
    if (e == nullptr || e->residency != AssetResidency::Stream ||
        !e->has_chunk_size || e->chunk_size == 0) {
      return 0;
    }
    const uint64_t count =
        (e->raw_size + static_cast<uint64_t>(e->chunk_size) - 1) /
        static_cast<uint64_t>(e->chunk_size);
    const uint64_t cap = std::numeric_limits<uint32_t>::max();
    return static_cast<uint32_t>(std::min<uint64_t>(count, cap));
  }

  struct StreamRange {
    size_t pack_index = 0;
    uint64_t offset = 0;
    size_t length = 0;
  };

  // Shared validation/location for stream reads. On success the chunk is
  // range-checked against the pack and stream statistics are updated exactly
  // once; callers read the bytes from the (lazy or in-memory) pack.
  Status ResolveStreamChunk(std::string_view id, uint32_t chunk_index,
                            StreamRange& out) {
    out = StreamRange{};
    uint32_t idx = 0;
    const AssetEntry* e = FindEntry(id, &idx);
    if (e == nullptr) {
      return Status::Error(ErrorCode::NotFound,
                           "asset not found: '" + std::string(id) + "'");
    }
    if (e->residency != AssetResidency::Stream) {
      return Status::Error(ErrorCode::InvalidArgument,
                           "asset '" + e->path + "' is not a stream entry");
    }
    if (!e->has_chunk_size || e->chunk_size == 0) {
      return Status::Error(ErrorCode::InvalidArgument,
                           "asset '" + e->path + "' has no chunk_size");
    }
    if (e->pack_index < 0 ||
        static_cast<size_t>(e->pack_index) >= packs.size()) {
      return Status::Error(ErrorCode::InvalidArgument,
                           "asset '" + e->path + "': invalid pack index");
    }
    const size_t pidx = static_cast<size_t>(e->pack_index);
    const PackEntry& pe = packs[pidx];
    const AssetPack& pack = open_packs[pidx];
    if (!pe.available || !pack.is_open()) {
      return Status::Error(ErrorCode::PackUnavailable,
                           "asset '" + e->path + "': pack '" + pe.id +
                               "' is unavailable" +
                               (pe.error.empty() ? "" : ": " + pe.error));
    }
    const uint64_t chunk = static_cast<uint64_t>(e->chunk_size);
    const uint64_t start = static_cast<uint64_t>(chunk_index) * chunk;
    if (start >= e->raw_size) {
      return Status::Error(
          ErrorCode::OutOfBounds,
          "asset '" + e->path + "': chunk " + std::to_string(chunk_index) +
              " out of range (chunk_count=" +
              std::to_string(StreamChunkCount(id)) + ")");
    }
    const uint64_t len = std::min<uint64_t>(chunk, e->raw_size - start);
    const uint64_t file_offset = e->offset + start;
    const uint64_t pack_size = pack.header().total_size;
    if (file_offset > pack_size || len > pack_size - file_offset) {
      return Status::Error(
          ErrorCode::PackCatalogMismatch,
          "asset '" + e->path + "': stream range exceeds pack '" + pe.id +
              "' size");
    }
    out.pack_index = pidx;
    out.offset = file_offset;
    out.length = static_cast<size_t>(len);
    stats.stream_reads += 1;
    stats.stream_bytes += len;
    return Status::Ok();
  }

  Status StreamChunk(std::string_view id, uint32_t chunk_index,
                     std::vector<uint8_t>& out) {
    StreamRange range;
    Status st = ResolveStreamChunk(id, chunk_index, range);
    if (!st.ok()) return st;
    const AssetPack& pack = open_packs[range.pack_index];
    std::vector<uint8_t> data(range.length);
    if (range.length > 0) {
      if (pack.is_lazy()) {
        st = pack.read_range(range.offset, range.length, data.data());
        if (!st.ok()) {
          return Status::Error(st.code, "asset '" + std::string(id) +
                                            "': stream read failed: " +
                                            st.message);
        }
      } else {
        const std::vector<uint8_t>& pack_bytes = pack.bytes();
        std::memcpy(data.data(),
                    pack_bytes.data() + static_cast<size_t>(range.offset),
                    range.length);
      }
    }
    out = std::move(data);
    return Status::Ok();
  }

  Status StreamChunkInto(std::string_view id, uint32_t chunk_index,
                         uint8_t* dst, size_t capacity, size_t* out_size) {
    if (out_size != nullptr) *out_size = 0;
    StreamRange range;
    Status st = ResolveStreamChunk(id, chunk_index, range);
    if (!st.ok()) return st;
    if (range.length > capacity || (range.length > 0 && dst == nullptr)) {
      return Status::Error(
          ErrorCode::InvalidArgument,
          "asset stream chunk buffer too small for '" + std::string(id) +
              "' chunk " + std::to_string(chunk_index) + " (" +
              std::to_string(range.length) + " bytes needed, " +
              std::to_string(capacity) + " available)");
    }
    if (range.length > 0) {
      const AssetPack& pack = open_packs[range.pack_index];
      if (pack.is_lazy()) {
        st = pack.read_range(range.offset, range.length, dst);
        if (!st.ok()) {
          return Status::Error(st.code, "asset '" + std::string(id) +
                                            "': stream read failed: " +
                                            st.message);
        }
      } else {
        const std::vector<uint8_t>& pack_bytes = pack.bytes();
        std::memcpy(dst,
                    pack_bytes.data() + static_cast<size_t>(range.offset),
                    range.length);
      }
    }
    if (out_size != nullptr) *out_size = range.length;
    return Status::Ok();
  }
};

// Cross-check one opened pack against every manifest entry bound to it.
Status AssetRegistry::Impl::ValidatePackCatalog(
    size_t pack_idx, const AssetPack& pack,
    const std::vector<PackEntry>& packs,
    const std::vector<AssetEntry>& entries) {
  std::set<std::string> expected;
  for (const AssetEntry& e : entries) {
    if (e.storage != AssetStorage::Pack || e.pack_index < 0 ||
        static_cast<size_t>(e.pack_index) != pack_idx) {
      continue;
    }
    expected.insert(e.path);
    const AssetInfo* info = pack.find(e.path);
    if (info == nullptr) {
      return Status::Error(
          ErrorCode::PackCatalogMismatch,
          "pack '" + packs[pack_idx].id + "': manifest entry '" + e.path +
              "' is missing from the pack index");
    }
    const std::optional<AssetType> expected_type =
        pack_type_for_category(e.type);
    if (!expected_type || info->type != *expected_type) {
      return Status::Error(
          ErrorCode::PackCatalogMismatch,
          "pack '" + packs[pack_idx].id + "': entry '" + e.path +
              "' has type '" + asset_type_name(info->type) +
              "', manifest type '" + asset_category_name(e.type) + "'");
    }
    const Compression expected_compression =
        e.codec == AssetCodec::Zlib ? Compression::Zlib : Compression::Stored;
    if (info->compression != expected_compression) {
      return Status::Error(
          ErrorCode::PackCatalogMismatch,
          "pack '" + packs[pack_idx].id + "': entry '" + e.path +
              "' compression '" + compression_name(info->compression) +
              "' does not match manifest codec '" +
              asset_codec_name(e.codec) + "'");
    }
    if (info->offset != e.offset || info->stored_size != e.size ||
        info->raw_size != e.raw_size) {
      return Status::Error(
          ErrorCode::PackCatalogMismatch,
          "pack '" + packs[pack_idx].id + "': entry '" + e.path +
              "' offset/size does not match manifest (pack " +
              std::to_string(info->offset) + "+" +
              std::to_string(info->stored_size) + "/" +
              std::to_string(info->raw_size) + ", manifest " +
              std::to_string(e.offset) + "+" + std::to_string(e.size) + "/" +
              std::to_string(e.raw_size) + ")");
    }
  }
  for (const AssetInfo& info : pack.entries()) {
    if (expected.find(info.path) == expected.end()) {
      return Status::Error(
          ErrorCode::PackCatalogMismatch,
          "pack '" + packs[pack_idx].id + "': pack entry '" + info.path +
              "' is not declared in the manifest for this pack");
    }
  }
  return Status::Ok();
}

Status AssetRegistry::Impl::Prepare(std::string_view manifest_json,
                                    const MountOptions& options,
                                    const std::string& root,
                                    std::unique_ptr<Impl>& impl_out) {
  auto impl = std::make_unique<Impl>();
  Status st = detail::parse_manifest_document(
      manifest_json, impl->info, impl->packs, impl->entries);
  if (!st.ok()) return st;

  impl->options = options;
  impl->root = root;
  impl->budget = options.cache_budget_bytes;
  for (const AssetEntry& e : impl->entries) {
    impl->index_by_path.emplace(e.path, e.index);
  }
  impl->open_packs.resize(impl->packs.size());
  for (PackEntry& pe : impl->packs) {
    pe.resource_path = JoinPath(root, pe.path);
    pe.available = true;
    pe.error.clear();
  }

  // Mount and validate every declared pack.
  for (size_t i = 0; i < impl->packs.size(); ++i) {
    PackEntry& pe = impl->packs[i];
    Status pack_status = Status::Ok();
    if (options.lazy_packs) {
      uint64_t file_size = 0;
      pack_status = StatFileSize(pe.resource_path, file_size);
      if (!pack_status.ok()) {
        pack_status = Status::Error(
            ErrorCode::PackUnavailable,
            "pack '" + pe.id + "' (" + pe.path +
                ") unavailable: " + pack_status.message);
      }
      if (pack_status.ok() && file_size != pe.bytes) {
        pack_status = Status::Error(
            ErrorCode::PackCatalogMismatch,
            "pack '" + pe.id + "' (" + pe.path + "): file is " +
                std::to_string(file_size) + " bytes, manifest declares " +
                std::to_string(pe.bytes));
      }
      if (pack_status.ok() && options.verify_pack_sha256) {
        std::string actual;
        const Status hash_status =
            HashFileSha256(pe.resource_path, file_size, actual);
        if (!hash_status.ok()) {
          pack_status = Status::Error(
              ErrorCode::IoError,
              "pack '" + pe.id + "' (" + pe.path +
                  "): " + hash_status.message);
        } else if (actual != pe.sha256) {
          pack_status = Status::Error(
              ErrorCode::ChecksumMismatch,
              "pack '" + pe.id + "' (" + pe.path + "): SHA-256 mismatch");
        }
      }
      if (pack_status.ok()) {
        Status open_status = AssetPack::open_file_lazy(pe.resource_path,
                                                       impl->open_packs[i]);
        if (!open_status.ok()) {
          pack_status = Status::Error(
              open_status.code, "pack '" + pe.id + "' (" + pe.path +
                                    "): " + open_status.message);
        }
      }
    } else {
      std::vector<uint8_t> file_bytes;
      pack_status = ReadFileBytes(pe.resource_path, file_bytes);
      if (!pack_status.ok()) {
        pack_status = Status::Error(
            ErrorCode::PackUnavailable,
            "pack '" + pe.id + "' (" + pe.path +
                ") unavailable: " + pack_status.message);
      }
      if (pack_status.ok() && file_bytes.size() != pe.bytes) {
        pack_status = Status::Error(
            ErrorCode::PackCatalogMismatch,
            "pack '" + pe.id + "' (" + pe.path + "): file is " +
                std::to_string(file_bytes.size()) +
                " bytes, manifest declares " + std::to_string(pe.bytes));
      }
      if (pack_status.ok() && options.verify_pack_sha256) {
        const std::string actual =
            detail::sha256_hex(file_bytes.data(), file_bytes.size());
        if (actual != pe.sha256) {
          pack_status = Status::Error(
              ErrorCode::ChecksumMismatch,
              "pack '" + pe.id + "' (" + pe.path + "): SHA-256 mismatch");
        }
      }
      if (pack_status.ok()) {
        Status open_status = AssetPack::open_memory(std::move(file_bytes),
                                                    impl->open_packs[i]);
        if (!open_status.ok()) {
          pack_status = Status::Error(
              open_status.code, "pack '" + pe.id + "' (" + pe.path +
                                    "): " + open_status.message);
        }
      }
    }
    if (pack_status.ok()) {
      pack_status = ValidatePackCatalog(i, impl->open_packs[i], impl->packs,
                                        impl->entries);
    }
    if (!pack_status.ok()) {
      if (!options.degrade_on_pack_failure) return pack_status;
      pe.available = false;
      pe.error = pack_status.message;
      impl->open_packs[i] = AssetPack();
    }
  }

  // Validate loose files at mount when requested (strict mode fails mount;
  // degrade mode defers failures to load time).
  if (options.validate_loose_on_mount) {
    for (const AssetEntry& e : impl->entries) {
      if (e.storage != AssetStorage::Loose) continue;
      Status loose_status = impl->CheckLooseFile(e, options.verify_loose_sha256);
      if (!loose_status.ok()) {
        if (options.degrade_on_pack_failure) continue;
        return loose_status;
      }
    }
  }

  // Load pinned resident entries eagerly.
  if (options.load_resident) {
    for (const AssetEntry& e : impl->entries) {
      if (e.residency != AssetResidency::Resident) continue;
      if (e.storage == AssetStorage::Pack && e.pack_index >= 0 &&
          static_cast<size_t>(e.pack_index) < impl->packs.size() &&
          !impl->packs[static_cast<size_t>(e.pack_index)].available) {
        if (options.degrade_on_pack_failure) continue;
      }
      AssetBytes ignored;
      Status resident_status =
          impl->LoadIndex(static_cast<uint32_t>(e.index), ignored);
      if (!resident_status.ok()) return resident_status;
    }
  }

  if (options.preload_on_mount) {
    Status preload_status =
        impl->PreloadAll(options.degrade_on_pack_failure);
    if (!preload_status.ok()) return preload_status;
  }

  impl->mounted = true;
  impl_out = std::move(impl);
  return Status::Ok();
}

// ---------------------------------------------------------------------------
// AssetRegistry public API
// ---------------------------------------------------------------------------

AssetRegistry::AssetRegistry() = default;
AssetRegistry::~AssetRegistry() = default;
AssetRegistry::AssetRegistry(AssetRegistry&&) noexcept = default;
AssetRegistry& AssetRegistry::operator=(AssetRegistry&&) noexcept = default;

Status AssetRegistry::mount(const MountOptions& options, AssetRegistry& out) {
  const std::string root = resolve_asset_root(options.asset_root);
  const std::string manifest_name =
      options.manifest_name.empty() ? std::string(kManifestFileName)
                                    : options.manifest_name;
  const std::string manifest_path = JoinPath(root, manifest_name);
  std::vector<uint8_t> manifest_bytes;
  Status st = ReadFileBytes(manifest_path, manifest_bytes);
  if (!st.ok()) {
    return Status::Error(ErrorCode::IoError,
                         "manifest '" + manifest_path + "': " + st.message);
  }
  const std::string_view text(
      reinterpret_cast<const char*>(manifest_bytes.data()),
      manifest_bytes.size());
  return mount_from_manifest_text(text, options, out);
}

Status AssetRegistry::mount_from_manifest_text(
    std::string_view manifest_json, const MountOptions& options,
    AssetRegistry& out) {
  const std::string root = resolve_asset_root(options.asset_root);
  std::unique_ptr<Impl> impl;
  Status st = Impl::Prepare(manifest_json, options, root, impl);
  if (!st.ok()) return st;
  out.impl_ = std::move(impl);
  return Status::Ok();
}

Status AssetRegistry::validate_manifest_json(std::string_view manifest_json,
                                             ManifestInfo* info,
                                             std::vector<PackEntry>* packs,
                                             std::vector<AssetEntry>* entries) {
  ManifestInfo parsed_info;
  std::vector<PackEntry> parsed_packs;
  std::vector<AssetEntry> parsed_entries;
  Status st = detail::parse_manifest_document(
      manifest_json, parsed_info, parsed_packs, parsed_entries);
  if (!st.ok()) return st;
  if (info != nullptr) *info = std::move(parsed_info);
  if (packs != nullptr) *packs = std::move(parsed_packs);
  if (entries != nullptr) *entries = std::move(parsed_entries);
  return Status::Ok();
}

bool AssetRegistry::mounted() const noexcept {
  return impl_ != nullptr && impl_->mounted;
}

const std::string& AssetRegistry::root() const noexcept {
  static const std::string kEmpty;
  return impl_ ? impl_->root : kEmpty;
}

const ManifestInfo& AssetRegistry::manifest_info() const noexcept {
  static const ManifestInfo kEmpty;
  return impl_ ? impl_->info : kEmpty;
}

const std::vector<PackEntry>& AssetRegistry::packs() const noexcept {
  static const std::vector<PackEntry> kEmpty;
  return impl_ ? impl_->packs : kEmpty;
}

const std::vector<AssetEntry>& AssetRegistry::entries() const noexcept {
  static const std::vector<AssetEntry> kEmpty;
  return impl_ ? impl_->entries : kEmpty;
}

const AssetEntry* AssetRegistry::find(std::string_view id) const noexcept {
  if (!impl_) return nullptr;
  return impl_->FindEntry(id, nullptr);
}

bool AssetRegistry::contains(std::string_view id) const noexcept {
  return find(id) != nullptr;
}

std::string AssetRegistry::resource_path(std::string_view id) const {
  if (!impl_) return std::string();
  const AssetEntry* e = impl_->FindEntry(id, nullptr);
  if (e == nullptr) return std::string();
  return impl_->ResourcePath(*e);
}

std::string AssetRegistry::pack_resource_path(std::string_view pack_id) const {
  if (!impl_) return std::string();
  for (const PackEntry& pe : impl_->packs) {
    if (pe.id == pack_id) return pe.resource_path;
  }
  return std::string();
}

std::string AssetRegistry::loose_path(std::string_view id) const {
  if (!impl_) return std::string();
  const AssetEntry* e = impl_->FindEntry(id, nullptr);
  if (e == nullptr || e->storage != AssetStorage::Loose) {
    return std::string();
  }
  return impl_->LoosePath(*e);
}

bool AssetRegistry::dependency_order(std::string_view id,
                                     std::vector<std::string>& out) const {
  if (!impl_) return false;
  return impl_->DependencyOrder(id, out);
}

Status AssetRegistry::load(std::string_view id, AssetBytes& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  AssetBytes result;
  Status st = impl_->Load(id, result);
  if (!st.ok()) return st;
  out = std::move(result);
  return Status::Ok();
}

Status AssetRegistry::preload(std::string_view id) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  AssetBytes ignored;
  return impl_->Load(id, ignored);
}

Status AssetRegistry::preload_all() {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  return impl_->PreloadAll(false);
}

Status AssetRegistry::evict(std::string_view id) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  return impl_->EvictEntry(id);
}

void AssetRegistry::clear_cache() {
  if (impl_) impl_->ClearCache();
}

void AssetRegistry::set_cache_budget_bytes(size_t bytes) {
  if (!impl_) return;
  impl_->budget = bytes;
  impl_->TrimToBudget();
}

size_t AssetRegistry::cache_budget_bytes() const {
  return impl_ ? impl_->budget : 0;
}

bool AssetRegistry::is_cached(std::string_view id) const {
  return impl_ ? impl_->IsCached(id) : false;
}

Status AssetRegistry::load_texture(std::string_view id, TextureAsset& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  uint32_t idx = 0;
  const AssetEntry* e = impl_->FindEntry(id, &idx);
  if (e == nullptr) {
    return Status::Error(ErrorCode::NotFound,
                         "asset not found: '" + std::string(id) + "'");
  }
  if (e->type != AssetCategory::Texture) {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' is " +
                             asset_category_name(e->type) +
                             ", not a texture");
  }
  AssetBytes bytes;
  Status st = impl_->LoadIndex(idx, bytes);
  if (!st.ok()) return st;
  TextureAsset result;
  result.entry = e;
  result.meta = e->meta.texture;
  result.gpu_direct = e->gpu_direct;
  result.align = e->align;
  result.raw_size = e->raw_size;
  result.bytes = std::move(bytes);
  out = std::move(result);
  return Status::Ok();
}

Status AssetRegistry::load_audio(std::string_view id, AudioAsset& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  uint32_t idx = 0;
  const AssetEntry* e = impl_->FindEntry(id, &idx);
  if (e == nullptr) {
    return Status::Error(ErrorCode::NotFound,
                         "asset not found: '" + std::string(id) + "'");
  }
  if (e->type != AssetCategory::Audio) {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' is " +
                             asset_category_name(e->type) + ", not audio");
  }
  AssetBytes bytes;
  Status st = impl_->LoadIndex(idx, bytes);
  if (!st.ok()) return st;
  AudioAsset result;
  result.entry = e;
  result.meta = e->meta.audio;
  result.format = e->format;
  result.raw_size = e->raw_size;
  result.bytes = std::move(bytes);
  out = std::move(result);
  return Status::Ok();
}

Status AssetRegistry::load_video(std::string_view id, VideoAsset& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  uint32_t idx = 0;
  const AssetEntry* e = impl_->FindEntry(id, &idx);
  if (e == nullptr) {
    return Status::Error(ErrorCode::NotFound,
                         "asset not found: '" + std::string(id) + "'");
  }
  if (e->type != AssetCategory::Video) {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' is " +
                             asset_category_name(e->type) + ", not video");
  }
  VideoAsset result;
  result.entry = e;
  result.meta = e->meta.video;
  result.size = e->raw_size;
  if (e->storage == AssetStorage::Loose) {
    Status st = impl_->CheckLooseFile(*e, impl_->options.verify_entry_sha256);
    if (!st.ok()) {
      impl_->stats.failed_loads += 1;
      return st;
    }
    result.loose = true;
    result.resource_path = impl_->LoosePath(*e);
    out = std::move(result);
    return Status::Ok();
  }
  AssetBytes bytes;
  Status st = impl_->LoadIndex(idx, bytes);
  if (!st.ok()) return st;
  result.loose = false;
  result.resource_path = impl_->packs[static_cast<size_t>(e->pack_index)]
                             .resource_path;
  result.bytes = std::move(bytes);
  out = std::move(result);
  return Status::Ok();
}

Status AssetRegistry::load_font(std::string_view id, FontAsset& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  uint32_t idx = 0;
  const AssetEntry* e = impl_->FindEntry(id, &idx);
  if (e == nullptr) {
    return Status::Error(ErrorCode::NotFound,
                         "asset not found: '" + std::string(id) + "'");
  }
  if (e->type != AssetCategory::Font) {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' is " +
                             asset_category_name(e->type) + ", not a font");
  }
  AssetBytes bytes;
  Status st = impl_->LoadIndex(idx, bytes);
  if (!st.ok()) return st;
  FontAsset result;
  result.entry = e;
  result.meta = e->meta.font;
  result.format = e->format;
  result.raw_size = e->raw_size;
  result.bytes = std::move(bytes);
  out = std::move(result);
  return Status::Ok();
}

Status AssetRegistry::load_data(std::string_view id, DataAsset& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  uint32_t idx = 0;
  const AssetEntry* e = impl_->FindEntry(id, &idx);
  if (e == nullptr) {
    return Status::Error(ErrorCode::NotFound,
                         "asset not found: '" + std::string(id) + "'");
  }
  if (e->type != AssetCategory::Data) {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' is " +
                             asset_category_name(e->type) + ", not data");
  }
  AssetBytes bytes;
  Status st = impl_->LoadIndex(idx, bytes);
  if (!st.ok()) return st;
  DataAsset result;
  result.entry = e;
  result.meta = e->meta.data;
  result.format = e->format;
  result.raw_size = e->raw_size;
  result.bytes = std::move(bytes);
  out = std::move(result);
  return Status::Ok();
}

Status AssetRegistry::load_text(std::string_view id, TextAsset& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  uint32_t idx = 0;
  const AssetEntry* e = impl_->FindEntry(id, &idx);
  if (e == nullptr) {
    return Status::Error(ErrorCode::NotFound,
                         "asset not found: '" + std::string(id) + "'");
  }
  if (e->type != AssetCategory::Data) {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' is " +
                             asset_category_name(e->type) +
                             ", not a utf-8 data entry");
  }
  if (e->meta.data.encoding != "utf-8") {
    return Status::Error(ErrorCode::TypeMismatch,
                         "asset '" + e->path + "' data encoding is '" +
                             e->meta.data.encoding + "', not 'utf-8'");
  }
  AssetBytes bytes;
  Status st = impl_->LoadIndex(idx, bytes);
  if (!st.ok()) return st;
  TextAsset result;
  result.entry = e;
  result.meta = e->meta.data;
  result.text.assign(reinterpret_cast<const char*>(bytes->data()),
                     bytes->size());
  out = std::move(result);
  return Status::Ok();
}

uint32_t AssetRegistry::stream_chunk_count(std::string_view id) const {
  if (!mounted()) return 0;
  return impl_->StreamChunkCount(id);
}

Status AssetRegistry::stream_chunk(std::string_view id, uint32_t chunk_index,
                                   std::vector<uint8_t>& out) {
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  return impl_->StreamChunk(id, chunk_index, out);
}

Status AssetRegistry::stream_chunk_into(std::string_view id, uint32_t chunk_index,
                                        uint8_t* dst, size_t capacity,
                                        size_t* out_size) {
  if (out_size != nullptr) *out_size = 0;
  if (!mounted()) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "asset registry is not mounted");
  }
  return impl_->StreamChunkInto(id, chunk_index, dst, capacity, out_size);
}

CacheStats AssetRegistry::stats() const {
  return impl_ ? impl_->stats : CacheStats{};
}

void AssetRegistry::reset_stats() {
  if (!impl_) return;
  CacheStats fresh;
  fresh.cache_bytes = impl_->stats.cache_bytes;
  fresh.cache_entries = impl_->stats.cache_entries;
  fresh.pinned_bytes = impl_->stats.pinned_bytes;
  impl_->stats = fresh;
}

bool AssetRegistry::compiled_for_ps4() noexcept {
#if defined(__ORBIS__) || defined(__PS4__) || defined(DG_TARGET_PS4)
  return true;
#else
  return false;
#endif
}

std::string AssetRegistry::default_asset_root(bool ps4_target) {
  return ps4_target ? std::string(kManifestPs4AssetRoot)
                    : std::string(kManifestHostDefaultRoot);
}

std::string AssetRegistry::resolve_asset_root(const std::string& explicit_root) {
  if (!explicit_root.empty()) return NormalizeRoot(explicit_root);
  const std::optional<std::string> env = GetEnvValue(kManifestRootEnvVar);
  if (env.has_value() && !env->empty()) return NormalizeRoot(*env);
  return DefaultRootForTarget();
}

}  // namespace dg::assets
