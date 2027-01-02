// dgpack.h - Runtime reader for Drunken Goddess converted asset bundles (.dgpack)
//
// Clean-room C++17 implementation. Format specification: docs/formats/dgpack.md
//
// Design goals:
//   * deterministic little-endian binary container for converted assets
//     (textures, audio, video, data, fonts, text, other)
//   * fully bounds-checked parsing (hostile/truncated packs fail cleanly)
//   * canonical virtual path lookup (ASCII lowercase, '/' separators)
//   * payload integrity via CRC-32 and optional zlib (RFC 1950/1951) entries
//   * PS4-friendly layout: contiguous aligned payloads, bytes usable as-is
//     after open_memory() (e.g. from mmap or async read), no exceptions raised
//     by the parser for malformed input.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::assets {

// ---------------------------------------------------------------------------
// Format constants (dgpack v1.0)
// ---------------------------------------------------------------------------

inline constexpr uint8_t kPackMagic[8] = {0x44, 0x47, 0x50, 0x41,
                                          0x43, 0x4B, 0x0D, 0x0A};  // "DGPACK\r\n"
inline constexpr uint16_t kVersionMajor = 1;
inline constexpr uint16_t kVersionMinor = 0;
inline constexpr uint32_t kHeaderSize = 64;
inline constexpr uint32_t kIndexHeaderSize = 16;
inline constexpr uint32_t kEntryRecordSize = 48;
inline constexpr uint32_t kDefaultAlignment = 16;
inline constexpr uint32_t kMaxAlignment = 65536;
inline constexpr uint32_t kMaxPathLength = 1024;
inline constexpr uint32_t kHeaderFlagSorted = 0x1u;
inline constexpr uint32_t kKnownHeaderFlags = kHeaderFlagSorted;
inline constexpr uint64_t kMaxEntryRawSize = 1ull << 30;  // 1 GiB safety cap
inline constexpr uint64_t kMaxPackSize = 8ull << 30;      // 8 GiB reader cap

enum class AssetType : uint16_t {
  Unknown = 0,
  Texture = 1,
  Audio = 2,
  Video = 3,
  Data = 4,
  Font = 5,
  Text = 6,
  Other = 7,
};

inline constexpr uint16_t kMaxAssetType = 7;

enum class Compression : uint16_t {
  Stored = 0,
  Zlib = 1,
};

enum class ErrorCode : uint8_t {
  Ok = 0,
  InvalidArgument,
  IoError,
  Truncated,
  BadMagic,
  UnsupportedVersion,
  BadHeader,
  BadHeaderChecksum,
  BadIndex,
  BadIndexChecksum,
  BadPath,
  DuplicatePath,
  UnsupportedCompression,
  EntryTooLarge,
  OutOfBounds,
  ChecksumMismatch,
  SizeMismatch,
  DecompressFailed,
  NotFound,
  // AssetRegistry / manifest-layer errors (appended for ABI/value stability).
  ManifestParseFailed,
  ManifestInvalid,
  PackCatalogMismatch,
  PackUnavailable,
  TypeMismatch,
  DependencyFailed,
  StreamEntry,
  CacheLimitExceeded,
};

struct Status {
  ErrorCode code = ErrorCode::Ok;
  std::string message;

  bool ok() const noexcept { return code == ErrorCode::Ok; }
  explicit operator bool() const noexcept { return ok(); }

  static Status Ok() { return Status{}; }
  static Status Error(ErrorCode c, std::string m) {
    Status s;
    s.code = c;
    s.message = std::move(m);
    return s;
  }
};

struct PackHeader {
  uint16_t version_major = kVersionMajor;
  uint16_t version_minor = kVersionMinor;
  uint32_t flags = 0;
  uint32_t entry_count = 0;
  uint64_t index_offset = 0;
  uint64_t index_size = 0;
  uint64_t total_size = 0;
  uint32_t index_crc32 = 0;
  uint32_t alignment = kDefaultAlignment;
};

struct AssetInfo {
  std::string path;  // canonical virtual path (lowercase, '/' separators)
  AssetType type = AssetType::Unknown;
  Compression compression = Compression::Stored;
  uint32_t flags = 0;  // reserved, must be 0 in v1
  uint64_t offset = 0;     // absolute offset of stored payload in the pack
  uint64_t stored_size = 0;  // bytes stored in the pack
  uint64_t raw_size = 0;     // uncompressed payload size in bytes
  uint32_t crc32 = 0;        // CRC-32 (IEEE) of the uncompressed payload
};

// ---------------------------------------------------------------------------
// Utility helpers (shared with the packer/test tooling)
// ---------------------------------------------------------------------------

const char* error_code_name(ErrorCode code) noexcept;
const char* asset_type_name(AssetType type) noexcept;
const char* compression_name(Compression compression) noexcept;

// Case-insensitive name lookup; returns nullopt for unknown names.
std::optional<AssetType> parse_asset_type(std::string_view name);
std::optional<Compression> parse_compression(std::string_view name);

// CRC-32 (IEEE 802.3, reflected polynomial 0xEDB88320). Matches Python
// zlib.crc32() and gzip. crc32_ieee(nullptr, 0) == 0.
uint32_t crc32_ieee(const void* data, size_t size) noexcept;

// Normalize a virtual path for lookup:
//   * '\' -> '/', ASCII A-Z -> a-z
//   * collapse repeated '/', strip leading/trailing '/'
//   * reject empty result, "." / ".." segments, controls, spaces,
//     non-ASCII bytes and the characters \ * ? < > | " :
//   * reject paths longer than kMaxPathLength bytes
// Returns nullopt when the path is not acceptable.
std::optional<std::string> normalize_path(std::string_view path);

// True when `path` is already in canonical stored form (the canonical form is
// strict: it must equal normalize_path(path) and contain only allowed bytes).
bool is_canonical_path(std::string_view path) noexcept;

// ---------------------------------------------------------------------------
// AssetPack
// ---------------------------------------------------------------------------

class AssetPack {
 public:
  AssetPack() = default;
  ~AssetPack() = default;
  AssetPack(AssetPack&&) noexcept = default;
  AssetPack& operator=(AssetPack&&) noexcept = default;
  AssetPack(const AssetPack&) = delete;
  AssetPack& operator=(const AssetPack&) = delete;

  // Open a pack from a file on disk. On failure `out` is left unchanged.
  // Only the header and index are read into memory; entry payloads are read
  // from the file on demand by read() and read_raw().
  static Status open_file(const std::string& path, AssetPack& out);

  // Open a pack from an owned memory buffer (also used by PS4 mmap/IO
  // integrations and tests). On failure `out` is left unchanged.
  static Status open_memory(std::vector<uint8_t> bytes, AssetPack& out);

  bool is_open() const noexcept { return open_; }
  bool is_file_backed() const noexcept { return file_ != nullptr; }
  const PackHeader& header() const noexcept { return header_; }
  const std::vector<AssetInfo>& entries() const noexcept { return entries_; }
  // Full pack bytes. File-backed packs load the file into memory on first
  // call; normal readers should use read()/read_path()/read_raw() instead so
  // pack payloads are never resident in memory all at once.
  const std::vector<uint8_t>& bytes() const noexcept;

  // Exact lookup. The query is normalized with normalize_path(); returns
  // nullptr when the path is invalid or not present.
  const AssetInfo* find(std::string_view path) const;
  bool contains(std::string_view path) const {
    return find(path) != nullptr;
  }

  // Entries whose canonical path starts with the normalized prefix. A
  // trailing slash in the prefix is preserved so "textures/" only matches
  // paths inside that directory. An empty prefix returns every entry.
  std::vector<const AssetInfo*> find_prefix(std::string_view prefix) const;

  // Entries with the given asset type, in canonical path order.
  std::vector<const AssetInfo*> find_type(AssetType type) const;

  // Decode (and verify) one entry. `info` must be one of entries().
  // `out` is only modified on success. Every call re-validates bounds,
  // decompresses when needed and verifies size + CRC-32.
  Status read(const AssetInfo& info, std::vector<uint8_t>& out) const;

  // Convenience lookup + read. Missing/invalid paths return NotFound.
  Status read_path(std::string_view path, std::vector<uint8_t>& out,
                   const AssetInfo** info_out = nullptr) const;

  // Read `size` raw bytes at absolute pack offset `offset` without decoding.
  // Used by streaming reads (stored stream entries) on both memory-backed and
  // file-backed packs. Bounds are validated against the pack size.
  Status read_raw(uint64_t offset, uint64_t size, uint8_t* dst) const;

  // True when this build delegates zlib decoding to a system zlib library
  // instead of the bundled clean-room inflate implementation.
  static bool built_with_system_zlib() noexcept;

 private:
  struct FileBacking;

  Status parse();
  uint64_t pack_size() const noexcept;
  bool owns(const AssetInfo& info) const noexcept;
  const AssetInfo* find_normalized(const std::string& canonical) const noexcept;

  bool open_ = false;
  PackHeader header_{};
  std::vector<AssetInfo> entries_;
  mutable std::vector<uint8_t> bytes_;
  std::shared_ptr<FileBacking> file_;
  // Sorted (canonical path -> index into entries_) pairs for O(log n) lookup.
  // Keys are owned copies so moving the pack never invalidates them.
  std::vector<std::pair<std::string, uint32_t>> lookup_;
};

}  // namespace dg::assets
