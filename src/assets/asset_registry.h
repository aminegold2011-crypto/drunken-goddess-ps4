// asset_registry.h - Runtime asset registry for mounted dgpack bundles and
// loose files described by a dg.asset-manifest/1 manifest.
//
// Clean-room C++17 implementation (task r10). The registry:
//   * parses and validates the same schema/semantic rules as
//     tools/ps4/validate_asset_manifest.py (docs/ps4/asset_manifest.schema.json)
//   * mounts every declared .dgpack plus loose files below a platform asset root
//     (host: explicit root / DG_ASSET_ROOT / ./assets; PS4: /app0/assets)
//   * cross-checks each pack catalog against the manifest (size, SHA-256,
//     per-entry path/offset/size/codec/type) and opens packs with AssetPack
//   * resolves canonical logical IDs to entries and cached raw payloads with
//     residency policies (resident / preload / ondemand / stream), dependency
//     ordering, priority/LRU cache eviction and statistics
//   * exposes typed accessors for texture/audio/video/font/data/text entries
//     and chunked reads for stream entries.
//
// Error handling is exception-free for malformed input: every fallible call
// returns dg::assets::Status. All lookups are deterministic and read-only after
// mount; mutating cache calls are intended for a single owner thread.
#pragma once

#include "assets/dgpack.h"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::assets {

// ---------------------------------------------------------------------------
// Manifest constants (docs/ps4/asset_pipeline.md sections 3, 7)
// ---------------------------------------------------------------------------

inline constexpr const char* kManifestSchemaId = "dg.asset-manifest/1";
inline constexpr const char* kManifestGameId = "drunken-goddess-reflux";
inline constexpr const char* kManifestPs4AssetRoot = "/app0/assets";
inline constexpr const char* kManifestHostDefaultRoot = "./assets";
inline constexpr const char* kManifestFileName = "manifest.json";
inline constexpr const char* kManifestRootEnvVar = "DG_ASSET_ROOT";

// ---------------------------------------------------------------------------
// Manifest enums and names
// ---------------------------------------------------------------------------

enum class AssetCategory : uint8_t {
  Texture = 0,
  Audio,
  Video,
  Data,
  Font,
  Shader,
  Raw,
};

enum class AssetResidency : uint8_t {
  Resident = 0,
  Preload,
  OnDemand,
  Stream,
};

enum class AssetCodec : uint8_t {
  None = 0,
  Zlib,
};

enum class AssetStorage : uint8_t {
  Pack = 0,
  Loose,
};

const char* asset_category_name(AssetCategory category) noexcept;
const char* asset_residency_name(AssetResidency residency) noexcept;
const char* asset_codec_name(AssetCodec codec) noexcept;
const char* asset_storage_name(AssetStorage storage) noexcept;

std::optional<AssetCategory> parse_asset_category(std::string_view name);
std::optional<AssetResidency> parse_asset_residency(std::string_view name);
std::optional<AssetCodec> parse_asset_codec(std::string_view name);
std::optional<AssetStorage> parse_asset_storage(std::string_view name);

// Manifest category -> dgpack entry type stored in the pack index
// (shader and raw map to AssetType::Other).
std::optional<AssetType> pack_type_for_category(AssetCategory category) noexcept;

// ---------------------------------------------------------------------------
// Manifest model
// ---------------------------------------------------------------------------

struct ManifestInfo {
  std::string schema = kManifestSchemaId;
  uint32_t manifest_version = 0;
  std::string game_id;
  std::string build_id;
  std::string generated_utc;
  bool has_generator = false;
  std::string generator;
  std::string asset_root = kManifestPs4AssetRoot;
  std::string byte_order = "little";
  uint32_t min_entry_alignment = 16;
  uint32_t page_alignment = 4096;
  uint32_t direct_memory_alignment = 0;
  bool has_io_hints = false;
  uint32_t default_chunk_bytes = 262144;
  uint32_t worker_threads = 2;
  uint32_t max_open_fds = 32;
};

struct PackEntry {
  std::string id;
  std::string path;
  std::string kind;
  uint64_t bytes = 0;
  std::string sha256;
  uint32_t priority = 0;
  // Populated during mount: resolved platform path (<root>/<path>).
  std::string resource_path;
  // False when degrade_on_pack_failure is enabled and the pack could not be
  // validated/opened; entries in it remain resolvable but fail to load.
  bool available = true;
  std::string error;
};

struct AssetBlock {
  uint64_t offset = 0;
  uint64_t size = 0;
  uint64_t raw_size = 0;
};

struct TextureMeta {
  uint32_t width = 0;
  uint32_t height = 0;
  std::string pixel_format;
  bool srgb = false;
  uint32_t mip_count = 0;
  bool has_pitch_bytes = false;
  uint64_t pitch_bytes = 0;
};

struct AudioMeta {
  uint32_t sample_rate = 0;
  uint32_t channels = 0;
  std::string sample_format;
  uint64_t duration_ms = 0;
  bool loop = false;
  bool has_bitrate_kbps = false;
  uint32_t bitrate_kbps = 0;
};

struct VideoMeta {
  std::string container;
  std::string video_codec;
  uint32_t width = 0;
  uint32_t height = 0;
  uint64_t duration_ms = 0;
  bool has_fps = false;
  double fps = 0.0;
  bool has_has_audio = false;
  bool has_audio = false;
  bool has_audio_codec = false;
  std::string audio_codec;
};

struct FontMeta {
  std::string family;
  std::string style;
  uint32_t glyph_count = 0;
  std::string kind;
};

struct DataMeta {
  std::string dataset;
  std::string encoding;
  bool has_schema = false;
  std::string schema;
};

struct ShaderMeta {
  std::string stage;
  std::string dialect;
};

struct RawMeta {
  std::string category;
};

struct AssetMeta {
  TextureMeta texture;
  AudioMeta audio;
  VideoMeta video;
  FontMeta font;
  DataMeta data;
  ShaderMeta shader;
  RawMeta raw;
};

struct AssetEntry {
  uint32_t index = 0;  // position in manifest entries[]
  std::string path;    // canonical logical id
  AssetCategory type = AssetCategory::Data;
  std::string format;
  AssetStorage storage = AssetStorage::Pack;
  std::string pack_id;  // empty for loose entries
  int32_t pack_index = -1;
  uint64_t offset = 0;
  uint64_t size = 0;      // stored bytes (compressed when codec=Zlib)
  uint64_t raw_size = 0;  // bytes after decompression
  AssetCodec codec = AssetCodec::None;
  uint32_t align = 16;
  AssetResidency residency = AssetResidency::OnDemand;
  uint32_t priority = 0;
  bool gpu_direct = false;
  bool has_chunk_size = false;
  uint32_t chunk_size = 0;
  std::vector<AssetBlock> blocks;
  bool has_sha256 = false;
  std::string sha256;  // 64 lowercase hex of the raw payload
  std::vector<std::string> deps;
  AssetMeta meta;
};

// ---------------------------------------------------------------------------
// Loaded payloads and typed accessors
// ---------------------------------------------------------------------------

using AssetBytes = std::shared_ptr<const std::vector<uint8_t>>;

// The entry pointers below reference immutable AssetRegistry storage and stay
// valid while the registry remains mounted (until destruction or re-mount).
struct TextureAsset {
  const AssetEntry* entry = nullptr;
  TextureMeta meta;
  bool gpu_direct = false;
  uint32_t align = 0;
  uint64_t raw_size = 0;
  AssetBytes bytes;
};

struct AudioAsset {
  const AssetEntry* entry = nullptr;
  AudioMeta meta;
  std::string format;
  uint64_t raw_size = 0;
  AssetBytes bytes;
};

struct VideoAsset {
  const AssetEntry* entry = nullptr;
  VideoMeta meta;
  bool loose = false;
  // Loose video: platform path handed to the system player. Packed video: the
  // pack resource path (payload also available via `bytes`).
  std::string resource_path;
  uint64_t size = 0;
  AssetBytes bytes;
};

struct FontAsset {
  const AssetEntry* entry = nullptr;
  FontMeta meta;
  std::string format;
  uint64_t raw_size = 0;
  AssetBytes bytes;
};

struct DataAsset {
  const AssetEntry* entry = nullptr;
  DataMeta meta;
  std::string format;
  uint64_t raw_size = 0;
  AssetBytes bytes;
};

// Text accessor: requires a manifest `data` entry with meta.encoding=utf-8.
struct TextAsset {
  const AssetEntry* entry = nullptr;
  DataMeta meta;
  std::string text;
};

struct CacheStats {
  uint64_t cache_hits = 0;
  uint64_t cache_misses = 0;
  uint64_t loads = 0;             // payloads successfully read from storage
  uint64_t evictions = 0;         // cached entries removed (policy/manual)
  uint64_t failed_loads = 0;      // storage read/decode/hash failures
  uint64_t dependency_loads = 0;  // loads triggered while resolving deps
  uint64_t cache_limit_hits = 0;  // attempts that could not fit the budget
  uint64_t bytes_read = 0;        // raw payload bytes read from storage
  uint64_t bytes_evicted = 0;
  uint64_t stream_reads = 0;      // stream_chunk calls that succeeded
  uint64_t stream_bytes = 0;
  // Current gauges (not reset by reset_stats()).
  uint64_t cache_bytes = 0;
  uint64_t cache_entries = 0;
  uint64_t pinned_bytes = 0;  // resident entries pinned in cache
};

// ---------------------------------------------------------------------------
// AssetRegistry
// ---------------------------------------------------------------------------

class AssetRegistry {
 public:
  struct MountOptions {
    // Explicit asset root. Empty => DG_ASSET_ROOT environment variable when
    // set, otherwise /app0/assets on PS4 targets or ./assets on host.
    std::string asset_root;
    std::string manifest_name = kManifestFileName;
    // Verify whole-pack SHA-256 against packs[].sha256 at mount (default on).
    bool verify_pack_sha256 = true;
    // Open pack files index-only and read entry payloads / stream chunks on
    // demand (default on). This keeps only headers + indexes resident instead
    // of whole pack files (the shipping bundle's packs total ~2.4 GB). Set to
    // false for the legacy behavior that loads every pack into memory at mount.
    bool lazy_packs = true;
    // Verify loose-file SHA-256 at mount when true (size is always checked).
    bool verify_loose_sha256 = false;
    // Verify per-entry raw payload SHA-256 on load when manifest declares it.
    bool verify_entry_sha256 = false;
    // Check loose files (existence/size) during mount. When false (or under
    // degrade mode), loose files are checked lazily on load.
    bool validate_loose_on_mount = true;
    // Eagerly load residency=resident entries during mount (pinned in cache).
    bool load_resident = true;
    // Also load residency=preload entries during mount.
    bool preload_on_mount = false;
    // On pack/loose validation failure: keep entries resolvable and return
    // typed load errors instead of failing mount. Default is strict.
    bool degrade_on_pack_failure = false;
    // Raw-payload cache budget in bytes; 0 means unlimited.
    size_t cache_budget_bytes = 64ull * 1024ull * 1024ull;
  };

  AssetRegistry();
  ~AssetRegistry();
  AssetRegistry(AssetRegistry&&) noexcept;
  AssetRegistry& operator=(AssetRegistry&&) noexcept;
  AssetRegistry(const AssetRegistry&) = delete;
  AssetRegistry& operator=(const AssetRegistry&) = delete;

  // Mount the manifest + packs + loose files from options. On failure `out`
  // is left unchanged.
  static Status mount(const MountOptions& options, AssetRegistry& out);

  // Mount using manifest JSON already in memory (path resolution still uses
  // options.asset_root / platform default). Useful for embedded manifests and
  // preflight validation. On failure `out` is left unchanged.
  static Status mount_from_manifest_text(std::string_view manifest_json,
                                         const MountOptions& options,
                                         AssetRegistry& out);

  // Parse + validate a manifest document without touching the filesystem
  // (schema + all semantic rules enforced by validate_asset_manifest.py).
  static Status validate_manifest_json(std::string_view manifest_json,
                                       ManifestInfo* info = nullptr,
                                       std::vector<PackEntry>* packs = nullptr,
                                       std::vector<AssetEntry>* entries = nullptr);

  bool mounted() const noexcept;
  // Resolved platform asset root (host path or /app0/assets).
  const std::string& root() const noexcept;
  const ManifestInfo& manifest_info() const noexcept;
  const std::vector<PackEntry>& packs() const noexcept;
  const std::vector<AssetEntry>& entries() const noexcept;

  // Canonical logical ID lookup (accepts the normalized form created by
  // normalize_path(); returns nullptr for unknown/invalid IDs).
  const AssetEntry* find(std::string_view id) const noexcept;
  bool contains(std::string_view id) const noexcept;

  // Platform resource paths: root + "/" + relative manifest path.
  // resource_path(entry) returns the loose file path or the entry's pack path.
  std::string resource_path(std::string_view id) const;
  std::string pack_resource_path(std::string_view pack_id) const;
  std::string loose_path(std::string_view id) const;

  // Dependency-first resolution order including the entry itself as the last
  // element (topological order). Returns false for unknown IDs.
  bool dependency_order(std::string_view id,
                        std::vector<std::string>& out) const;

  // Whole-entry cached load. Dependencies are loaded first. Stream entries are
  // rejected with ErrorCode::StreamEntry (use stream_chunk()).
  Status load(std::string_view id, AssetBytes& out);

  // Load one preload-class entry (or any non-stream entry) into cache.
  Status preload(std::string_view id);
  // Load every residency=preload entry in ascending priority/path order.
  Status preload_all();

  // Cache controls.
  Status evict(std::string_view id);
  void clear_cache();  // drops all evictable (non-resident) cached entries
  void set_cache_budget_bytes(size_t bytes);
  size_t cache_budget_bytes() const;
  bool is_cached(std::string_view id) const;

  // Typed accessors. Wrong manifest type -> ErrorCode::TypeMismatch.
  // Video entries: loose videos are not read into RAM; resource_path is filled
  // for the platform player. Packed videos load bytes normally.
  Status load_texture(std::string_view id, TextureAsset& out);
  Status load_audio(std::string_view id, AudioAsset& out);
  Status load_video(std::string_view id, VideoAsset& out);
  Status load_font(std::string_view id, FontAsset& out);
  Status load_data(std::string_view id, DataAsset& out);
  Status load_text(std::string_view id, TextAsset& out);

  // Streaming reads for residency=stream entries: chunk n covers
  // [n*chunk_size, min((n+1)*chunk_size, raw_size)). No full-entry cache.
  uint32_t stream_chunk_count(std::string_view id) const;
  Status stream_chunk(std::string_view id, uint32_t chunk_index,
                      std::vector<uint8_t>& out);
  // Allocation-free variant of stream_chunk(): copies the chunk into a caller
  // buffer. Fails with InvalidArgument when capacity is too small (the required
  // size is not exposed on error; callers size the buffer from chunk_size /
  // metadata) and updates the same stream_reads / stream_bytes statistics.
  Status stream_chunk_into(std::string_view id, uint32_t chunk_index,
                           uint8_t* dst, size_t capacity,
                           size_t* out_size = nullptr);

  CacheStats stats() const;
  void reset_stats();

  // Platform path helpers (host/PS4 selection).
  static bool compiled_for_ps4() noexcept;
  static std::string default_asset_root(bool ps4_target);
  static std::string resolve_asset_root(const std::string& explicit_root);

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::assets
