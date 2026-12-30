// dgpack.cpp - Runtime reader implementation for dgpack v1.0 bundles.
#include "assets/dgpack.h"

#include <algorithm>
#include <cctype>
#include <cstring>
#include <fstream>
#include <limits>
#include <memory>
#include <mutex>
#include <utility>

#include "inflate.h"

namespace dg::assets {

// File-backed state for packs opened with open_file_lazy(). The stream is
// guarded by a mutex because AssetPack::read()/read_range() are const and may
// be called from different threads (e.g. streaming worker + main thread).
struct LazySource {
  std::ifstream file;
  mutable std::mutex mutex;
  uint64_t size = 0;
};

namespace {

uint16_t ReadU16(const uint8_t* p) noexcept {
  return static_cast<uint16_t>(static_cast<uint16_t>(p[0]) |
                               static_cast<uint16_t>(static_cast<uint16_t>(p[1]) << 8));
}

uint32_t ReadU32(const uint8_t* p) noexcept {
  return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
         (static_cast<uint32_t>(p[2]) << 16) | (static_cast<uint32_t>(p[3]) << 24);
}

uint64_t ReadU64(const uint8_t* p) noexcept {
  return static_cast<uint64_t>(ReadU32(p)) |
         (static_cast<uint64_t>(ReadU32(p + 4)) << 32);
}

std::string ToLowerAscii(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (const char ch : text) {
    unsigned char c = static_cast<unsigned char>(ch);
    if (c >= 'A' && c <= 'Z') c = static_cast<unsigned char>(c - 'A' + 'a');
    out.push_back(static_cast<char>(c));
  }
  return out;
}

bool IsForbiddenPathChar(unsigned char c) noexcept {
  switch (c) {
    case '\\':
    case '*':
    case '?':
    case '<':
    case '>':
    case '|':
    case '"':
    case ':':
      return true;
    default:
      return false;
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Names and parsing helpers
// ---------------------------------------------------------------------------

const char* error_code_name(ErrorCode code) noexcept {
  switch (code) {
    case ErrorCode::Ok: return "ok";
    case ErrorCode::InvalidArgument: return "invalid_argument";
    case ErrorCode::IoError: return "io_error";
    case ErrorCode::Truncated: return "truncated";
    case ErrorCode::BadMagic: return "bad_magic";
    case ErrorCode::UnsupportedVersion: return "unsupported_version";
    case ErrorCode::BadHeader: return "bad_header";
    case ErrorCode::BadHeaderChecksum: return "bad_header_checksum";
    case ErrorCode::BadIndex: return "bad_index";
    case ErrorCode::BadIndexChecksum: return "bad_index_checksum";
    case ErrorCode::BadPath: return "bad_path";
    case ErrorCode::DuplicatePath: return "duplicate_path";
    case ErrorCode::UnsupportedCompression: return "unsupported_compression";
    case ErrorCode::EntryTooLarge: return "entry_too_large";
    case ErrorCode::OutOfBounds: return "out_of_bounds";
    case ErrorCode::ChecksumMismatch: return "checksum_mismatch";
    case ErrorCode::SizeMismatch: return "size_mismatch";
    case ErrorCode::DecompressFailed: return "decompress_failed";
    case ErrorCode::NotFound: return "not_found";
    case ErrorCode::ManifestParseFailed: return "manifest_parse_failed";
    case ErrorCode::ManifestInvalid: return "manifest_invalid";
    case ErrorCode::PackCatalogMismatch: return "pack_catalog_mismatch";
    case ErrorCode::PackUnavailable: return "pack_unavailable";
    case ErrorCode::TypeMismatch: return "type_mismatch";
    case ErrorCode::DependencyFailed: return "dependency_failed";
    case ErrorCode::StreamEntry: return "stream_entry";
    case ErrorCode::CacheLimitExceeded: return "cache_limit_exceeded";
  }
  return "unknown";
}

const char* asset_type_name(AssetType type) noexcept {
  switch (type) {
    case AssetType::Unknown: return "unknown";
    case AssetType::Texture: return "texture";
    case AssetType::Audio: return "audio";
    case AssetType::Video: return "video";
    case AssetType::Data: return "data";
    case AssetType::Font: return "font";
    case AssetType::Text: return "text";
    case AssetType::Other: return "other";
  }
  return "unknown";
}

const char* compression_name(Compression compression) noexcept {
  switch (compression) {
    case Compression::Stored: return "stored";
    case Compression::Zlib: return "zlib";
  }
  return "unknown";
}

std::optional<AssetType> parse_asset_type(std::string_view name) {
  const std::string lower = ToLowerAscii(name);
  for (uint16_t v = 0; v <= kMaxAssetType; ++v) {
    const AssetType type = static_cast<AssetType>(v);
    if (lower == asset_type_name(type)) return type;
  }
  return std::nullopt;
}

std::optional<Compression> parse_compression(std::string_view name) {
  const std::string lower = ToLowerAscii(name);
  if (lower == "stored") return Compression::Stored;
  if (lower == "zlib") return Compression::Zlib;
  return std::nullopt;
}

// ---------------------------------------------------------------------------
// Path handling
// ---------------------------------------------------------------------------

std::optional<std::string> normalize_path(std::string_view path) {
  std::string out;
  out.reserve(std::min<size_t>(path.size(), kMaxPathLength));
  for (const char ch : path) {
    unsigned char c = static_cast<unsigned char>(ch);
    if (c >= 'A' && c <= 'Z') c = static_cast<unsigned char>(c - 'A' + 'a');
    if (c == '\\') c = '/';
    if (c < 0x21 || c > 0x7E) return std::nullopt;
    if (IsForbiddenPathChar(c)) return std::nullopt;
    if (c == '/') {
      if (out.empty() || out.back() == '/') continue;  // strip leading, collapse
      out.push_back('/');
      if (out.size() > kMaxPathLength) return std::nullopt;
      continue;
    }
    out.push_back(static_cast<char>(c));
    if (out.size() > kMaxPathLength) return std::nullopt;
  }
  while (!out.empty() && out.back() == '/') out.pop_back();  // strip trailing
  if (out.empty()) return std::nullopt;

  // Reject "." and ".." segments anywhere in the path.
  size_t start = 0;
  while (start <= out.size()) {
    const size_t slash = out.find('/', start);
    const size_t end = (slash == std::string::npos) ? out.size() : slash;
    const std::string_view segment(out.data() + start, end - start);
    if (segment.empty() || segment == "." || segment == "..") return std::nullopt;
    if (slash == std::string::npos) break;
    start = slash + 1;
  }
  return out;
}

bool is_canonical_path(std::string_view path) noexcept {
  if (path.empty() || path.size() > kMaxPathLength) return false;
  // noexcept wrapper: normalize_path only allocates; catch allocation failure.
  try {
    const auto normalized = normalize_path(path);
    return normalized.has_value() && *normalized == path;
  } catch (...) {
    return false;
  }
}

// ---------------------------------------------------------------------------
// AssetPack: opening and parsing
// ---------------------------------------------------------------------------

Status AssetPack::open_file(const std::string& path, AssetPack& out) {
  std::ifstream file(path, std::ios::binary | std::ios::ate);
  if (!file) {
    return Status::Error(ErrorCode::IoError, "cannot open pack file: " + path);
  }
  const std::streamoff end = file.tellg();
  if (end < 0) {
    return Status::Error(ErrorCode::IoError, "cannot determine size of pack file: " + path);
  }
  const uint64_t size = static_cast<uint64_t>(end);
  if (size > kMaxPackSize) {
    return Status::Error(ErrorCode::EntryTooLarge,
                         "pack file exceeds reader limit (8 GiB): " + path);
  }
  std::vector<uint8_t> bytes(static_cast<size_t>(size));
  file.seekg(0, std::ios::beg);
  if (size != 0) {
    file.read(reinterpret_cast<char*>(bytes.data()),
              static_cast<std::streamsize>(size));
    if (!file || static_cast<uint64_t>(file.gcount()) != size) {
      return Status::Error(ErrorCode::IoError, "short read while loading pack file: " + path);
    }
  }
  return open_memory(std::move(bytes), out);
}

Status AssetPack::open_memory(std::vector<uint8_t> bytes, AssetPack& out) {
  AssetPack tmp;
  tmp.bytes_ = std::move(bytes);
  Status status = tmp.parse();
  if (!status.ok()) return status;
  out = std::move(tmp);
  return Status::Ok();
}

namespace {

struct HeaderInfo {
  uint16_t major = 0;
  uint16_t minor = 0;
  uint32_t flags = 0;
  uint32_t entry_count = 0;
  uint32_t alignment = 0;
  uint32_t index_crc = 0;
  uint64_t index_offset = 0;
  uint64_t index_size = 0;
  uint64_t total_size = 0;
};

// Header validation shared by open_memory()/open_file() and open_file_lazy().
// Keeps the original check order and error messages for both open modes.
Status ValidatePackHeader(const uint8_t* data, uint64_t size, HeaderInfo* out) {
  if (size < kHeaderSize) {
    return Status::Error(ErrorCode::Truncated,
                         "buffer is smaller than the 64-byte dgpack header (" +
                             std::to_string(size) + " bytes)");
  }
  if (std::memcmp(data, kPackMagic, sizeof(kPackMagic)) != 0) {
    return Status::Error(ErrorCode::BadMagic, "bad dgpack magic");
  }
  const uint16_t major = ReadU16(data + 8);
  const uint16_t minor = ReadU16(data + 10);
  if (major != kVersionMajor || minor != kVersionMinor) {
    return Status::Error(ErrorCode::UnsupportedVersion,
                         "unsupported dgpack version " + std::to_string(major) + "." +
                             std::to_string(minor) + " (reader supports " +
                             std::to_string(kVersionMajor) + "." +
                             std::to_string(kVersionMinor) + ")");
  }
  const uint32_t header_size = ReadU32(data + 12);
  if (header_size != kHeaderSize) {
    return Status::Error(ErrorCode::BadHeader,
                         "header_size is " + std::to_string(header_size) + ", expected 64");
  }
  const uint32_t stored_header_crc = ReadU32(data + 60);
  const uint32_t actual_header_crc = crc32_ieee(data, 60);
  if (stored_header_crc != actual_header_crc) {
    return Status::Error(ErrorCode::BadHeaderChecksum, "header CRC-32 mismatch");
  }

  const uint32_t flags = ReadU32(data + 16);
  const uint32_t entry_count = ReadU32(data + 20);
  const uint64_t index_offset = ReadU64(data + 24);
  const uint64_t index_size = ReadU64(data + 32);
  const uint64_t total_size = ReadU64(data + 40);
  const uint32_t index_crc = ReadU32(data + 48);
  const uint32_t alignment = ReadU32(data + 52);
  const uint32_t reserved = ReadU32(data + 56);

  if (reserved != 0) {
    return Status::Error(ErrorCode::BadHeader, "reserved header field must be 0");
  }
  if ((flags & ~kKnownHeaderFlags) != 0) {
    return Status::Error(ErrorCode::BadHeader,
                         "unknown header flags 0x" + std::to_string(flags));
  }
  if (alignment == 0 || alignment > kMaxAlignment ||
      (alignment & (alignment - 1)) != 0) {
    return Status::Error(ErrorCode::BadHeader,
                         "data_alignment must be a power of two in [1, 65536]");
  }
  if (total_size > kMaxPackSize) {
    return Status::Error(ErrorCode::EntryTooLarge,
                         "pack total_size exceeds 8 GiB reader limit");
  }
  if (size < total_size) {
    return Status::Error(ErrorCode::Truncated,
                         "pack truncated: total_size=" + std::to_string(total_size) +
                             " but buffer has " + std::to_string(size) + " bytes");
  }
  if (size > total_size) {
    return Status::Error(ErrorCode::BadHeader,
                         "trailing bytes after declared total_size (" +
                             std::to_string(size - total_size) + " extra bytes)");
  }
  if (index_offset < kHeaderSize || (index_offset % 8) != 0) {
    return Status::Error(ErrorCode::BadHeader,
                         "index_offset must be >= 64 and 8-byte aligned");
  }
  if (index_size < kIndexHeaderSize) {
    return Status::Error(ErrorCode::BadHeader,
                         "index_size is smaller than 16-byte index header");
  }
  if (index_offset > total_size || index_size > total_size - index_offset) {
    return Status::Error(ErrorCode::BadHeader,
                         "index section extends beyond total_size");
  }
  out->major = major;
  out->minor = minor;
  out->flags = flags;
  out->entry_count = entry_count;
  out->index_offset = index_offset;
  out->index_size = index_size;
  out->total_size = total_size;
  out->index_crc = index_crc;
  out->alignment = alignment;
  return Status::Ok();
}

}  // namespace

Status AssetPack::open_file_lazy(const std::string& path, AssetPack& out) {
  std::ifstream file(path, std::ios::binary | std::ios::ate);
  if (!file) {
    return Status::Error(ErrorCode::IoError, "cannot open pack file: " + path);
  }
  const std::streamoff end = file.tellg();
  if (end < 0) {
    return Status::Error(ErrorCode::IoError,
                         "cannot determine size of pack file: " + path);
  }
  const uint64_t size = static_cast<uint64_t>(end);
  if (size > kMaxPackSize) {
    return Status::Error(ErrorCode::EntryTooLarge,
                         "pack file exceeds reader limit (8 GiB): " + path);
  }
  if (size < kHeaderSize) {
    return Status::Error(ErrorCode::Truncated,
                         "buffer is smaller than the 64-byte dgpack header (" +
                             std::to_string(size) + " bytes)");
  }
  uint8_t header[kHeaderSize];
  file.seekg(0, std::ios::beg);
  file.read(reinterpret_cast<char*>(header),
            static_cast<std::streamsize>(kHeaderSize));
  if (!file || static_cast<uint64_t>(file.gcount()) != kHeaderSize) {
    return Status::Error(ErrorCode::IoError,
                         "short read while reading pack header: " + path);
  }
  HeaderInfo h;
  Status status = ValidatePackHeader(header, size, &h);
  if (!status.ok()) return status;

  // Read only the index section; payload bytes stay in the file.
  if (h.index_size > static_cast<uint64_t>(std::numeric_limits<size_t>::max())) {
    return Status::Error(ErrorCode::EntryTooLarge, "index section too large");
  }
  std::vector<uint8_t> index(static_cast<size_t>(h.index_size));
  file.clear();
  file.seekg(static_cast<std::streamoff>(h.index_offset), std::ios::beg);
  if (!file) {
    return Status::Error(ErrorCode::IoError,
                         "cannot seek to pack index: " + path);
  }
  file.read(reinterpret_cast<char*>(index.data()),
            static_cast<std::streamsize>(index.size()));
  if (!file || file.gcount() != static_cast<std::streamsize>(index.size())) {
    return Status::Error(ErrorCode::IoError,
                         "short read while reading pack index: " + path);
  }
  const uint32_t actual_index_crc =
      crc32_ieee(index.data(), index.size());
  if (actual_index_crc != h.index_crc) {
    return Status::Error(ErrorCode::BadIndexChecksum, "index CRC-32 mismatch");
  }

  AssetPack tmp;
  status = tmp.parse_index(index.data(), h.flags, h.entry_count,
                           h.index_offset, h.index_size, h.total_size,
                           h.index_crc, h.alignment, h.major, h.minor);
  if (!status.ok()) return status;
  auto lazy = std::make_shared<LazySource>();
  lazy->file = std::move(file);
  lazy->size = size;
  tmp.lazy_ = std::move(lazy);
  out = std::move(tmp);
  return Status::Ok();
}

Status AssetPack::parse() {
  entries_.clear();
  lookup_.clear();
  open_ = false;
  lazy_.reset();

  const uint8_t* data = bytes_.data();
  const uint64_t size = static_cast<uint64_t>(bytes_.size());
  HeaderInfo h;
  Status status = ValidatePackHeader(data, size, &h);
  if (!status.ok()) return status;
  const uint32_t actual_index_crc =
      crc32_ieee(data + h.index_offset, static_cast<size_t>(h.index_size));
  if (actual_index_crc != h.index_crc) {
    return Status::Error(ErrorCode::BadIndexChecksum, "index CRC-32 mismatch");
  }
  return parse_index(data + h.index_offset, h.flags, h.entry_count,
                     h.index_offset, h.index_size, h.total_size, h.index_crc,
                     h.alignment, h.major, h.minor);
}

Status AssetPack::parse_index(const uint8_t* index, uint32_t flags,
                              uint32_t entry_count, uint64_t index_offset,
                              uint64_t index_size, uint64_t total_size,
                              uint32_t index_crc, uint32_t alignment,
                              uint16_t major, uint16_t minor) {
  entries_.clear();
  lookup_.clear();
  open_ = false;

  const uint32_t index_count = ReadU32(index);
  const uint32_t path_blob_size = ReadU32(index + 4);
  const uint32_t entry_record_size = ReadU32(index + 8);
  const uint32_t index_reserved = ReadU32(index + 12);
  if (index_reserved != 0) {
    return Status::Error(ErrorCode::BadIndex, "index reserved field must be 0");
  }
  if (entry_record_size != kEntryRecordSize) {
    return Status::Error(ErrorCode::BadIndex,
                         "index entry_size is " + std::to_string(entry_record_size) +
                             ", expected 48");
  }
  if (index_count != entry_count) {
    return Status::Error(ErrorCode::BadIndex,
                         "index entry count " + std::to_string(index_count) +
                             " differs from header entry_count " +
                             std::to_string(entry_count));
  }
  const uint64_t records_bytes = static_cast<uint64_t>(entry_count) * kEntryRecordSize;
  if (records_bytes > index_size - kIndexHeaderSize) {
    return Status::Error(ErrorCode::BadIndex, "entry table exceeds index_size");
  }
  const uint64_t path_blob_offset = kIndexHeaderSize + records_bytes;
  if (static_cast<uint64_t>(path_blob_size) != index_size - path_blob_offset) {
    return Status::Error(ErrorCode::BadIndex, "path_blob_size does not match index_size");
  }

  const uint64_t index_end = index_offset + index_size;
  const uint64_t data_start = (index_end + alignment - 1) / alignment * alignment;

  struct PayloadRange {
    uint64_t begin;
    uint64_t end;
  };
  std::vector<PayloadRange> ranges;
  entries_.reserve(entry_count);
  lookup_.reserve(entry_count);
  ranges.reserve(entry_count);

  const bool sorted_flag = (flags & kHeaderFlagSorted) != 0;
  for (uint32_t i = 0; i < entry_count; ++i) {
    const uint8_t* rec = index + kIndexHeaderSize + static_cast<size_t>(i) * kEntryRecordSize;
    const uint32_t path_offset = ReadU32(rec);
    const uint32_t path_length = ReadU32(rec + 4);
    const uint16_t type_raw = ReadU16(rec + 8);
    const uint16_t compression_raw = ReadU16(rec + 10);
    const uint32_t entry_flags = ReadU32(rec + 12);
    const uint64_t offset = ReadU64(rec + 16);
    const uint64_t stored_size = ReadU64(rec + 24);
    const uint64_t raw_size = ReadU64(rec + 32);
    const uint32_t entry_crc = ReadU32(rec + 40);
    const uint32_t entry_reserved = ReadU32(rec + 44);

    if (entry_flags != 0 || entry_reserved != 0) {
      return Status::Error(ErrorCode::BadIndex,
                           "entry " + std::to_string(i) + " has non-zero flags/reserved");
    }
    if (path_offset < path_blob_offset || path_offset > index_size ||
        path_length > index_size - path_offset) {
      return Status::Error(ErrorCode::BadIndex,
                           "entry " + std::to_string(i) + " path range is outside path blob");
    }
    if (path_length == 0 || path_length > kMaxPathLength) {
      return Status::Error(ErrorCode::BadPath,
                           "entry " + std::to_string(i) + " path length is invalid");
    }
    std::string path(reinterpret_cast<const char*>(index + path_offset), path_length);
    if (!is_canonical_path(path)) {
      return Status::Error(ErrorCode::BadPath,
                           "entry " + std::to_string(i) + " path is not canonical: '" +
                               path + "'");
    }
    if (sorted_flag && i > 0) {
      const int cmp = path.compare(entries_.back().path);
      if (cmp == 0) {
        return Status::Error(ErrorCode::DuplicatePath, "duplicate path: " + path);
      }
      if (cmp < 0) {
        return Status::Error(ErrorCode::BadIndex,
                             "entries are not sorted but sorted flag is set (entry " +
                                 std::to_string(i) + ")");
      }
    }
    if (type_raw > kMaxAssetType) {
      return Status::Error(ErrorCode::BadIndex,
                           "entry " + std::to_string(i) + " has invalid asset type " +
                               std::to_string(type_raw));
    }
    if (compression_raw != static_cast<uint16_t>(Compression::Stored) &&
        compression_raw != static_cast<uint16_t>(Compression::Zlib)) {
      return Status::Error(ErrorCode::UnsupportedCompression,
                           "entry " + std::to_string(i) + " uses unsupported compression " +
                               std::to_string(compression_raw));
    }
    const Compression compression = static_cast<Compression>(compression_raw);
    if (raw_size > kMaxEntryRawSize) {
      return Status::Error(ErrorCode::EntryTooLarge,
                           "entry " + std::to_string(i) + " raw_size exceeds 1 GiB limit");
    }
    if (compression == Compression::Stored && stored_size != raw_size) {
      return Status::Error(ErrorCode::BadIndex,
                           "entry " + std::to_string(i) +
                               " is stored but stored_size != raw_size");
    }
    if ((offset % alignment) != 0) {
      return Status::Error(ErrorCode::BadIndex,
                           "entry " + std::to_string(i) +
                               " payload offset is not aligned to data_alignment");
    }
    if (offset < data_start) {
      return Status::Error(ErrorCode::BadIndex,
                           "entry " + std::to_string(i) +
                               " payload overlaps header/index");
    }
    if (offset > total_size || stored_size > total_size - offset) {
      return Status::Error(ErrorCode::OutOfBounds,
                           "entry " + std::to_string(i) + " payload extends beyond pack");
    }
    if (stored_size != 0) {
      ranges.push_back(PayloadRange{offset, offset + stored_size});
    }
    AssetInfo info;
    info.path = std::move(path);
    info.type = static_cast<AssetType>(type_raw);
    info.compression = compression;
    info.flags = entry_flags;
    info.offset = offset;
    info.stored_size = stored_size;
    info.raw_size = raw_size;
    info.crc32 = entry_crc;
    entries_.push_back(std::move(info));
  }

  for (uint32_t i = 0; i < entries_.size(); ++i) {
    lookup_.emplace_back(entries_[i].path, i);
  }
  std::sort(lookup_.begin(), lookup_.end(),
            [](const std::pair<std::string, uint32_t>& a,
               const std::pair<std::string, uint32_t>& b) {
              return a.first < b.first;
            });
  for (size_t i = 1; i < lookup_.size(); ++i) {
    if (lookup_[i - 1].first == lookup_[i].first) {
      return Status::Error(ErrorCode::DuplicatePath, "duplicate path: " + lookup_[i].first);
    }
  }

  std::sort(ranges.begin(), ranges.end(),
            [](const PayloadRange& a, const PayloadRange& b) {
              return a.begin < b.begin || (a.begin == b.begin && a.end < b.end);
            });
  for (size_t i = 1; i < ranges.size(); ++i) {
    if (ranges[i].begin < ranges[i - 1].end) {
      return Status::Error(ErrorCode::BadIndex, "entry payload ranges overlap");
    }
  }

  header_.version_major = major;
  header_.version_minor = minor;
  header_.flags = flags;
  header_.entry_count = entry_count;
  header_.index_offset = index_offset;
  header_.index_size = index_size;
  header_.total_size = total_size;
  header_.index_crc32 = index_crc;
  header_.alignment = alignment;
  open_ = true;
  return Status::Ok();
}

// ---------------------------------------------------------------------------
// AssetPack: lookup and reading
// ---------------------------------------------------------------------------

const AssetInfo* AssetPack::find_normalized(const std::string& canonical) const noexcept {
  const auto it = std::lower_bound(
      lookup_.begin(), lookup_.end(), canonical,
      [](const std::pair<std::string, uint32_t>& entry, const std::string& key) {
        return entry.first < key;
      });
  if (it == lookup_.end() || it->first != canonical) return nullptr;
  return &entries_[it->second];
}

const AssetInfo* AssetPack::find(std::string_view path) const {
  if (!open_) return nullptr;
  const auto normalized = normalize_path(path);
  if (!normalized) return nullptr;
  return find_normalized(*normalized);
}

std::vector<const AssetInfo*> AssetPack::find_prefix(std::string_view prefix) const {
  std::vector<const AssetInfo*> result;
  if (!open_) return result;
  std::string normalized_prefix;
  if (!prefix.empty()) {
    const bool trailing_slash = (prefix.back() == '/' || prefix.back() == '\\');
    const auto normalized = normalize_path(prefix);
    if (!normalized) return result;
    normalized_prefix = *normalized;
    if (trailing_slash) normalized_prefix.push_back('/');
  }
  for (const AssetInfo& info : entries_) {
    if (normalized_prefix.empty() ||
        (info.path.size() >= normalized_prefix.size() &&
         info.path.compare(0, normalized_prefix.size(), normalized_prefix) == 0)) {
      result.push_back(&info);
    }
  }
  if (!(header_.flags & kHeaderFlagSorted)) {
    std::sort(result.begin(), result.end(),
              [](const AssetInfo* a, const AssetInfo* b) { return a->path < b->path; });
  }
  return result;
}

std::vector<const AssetInfo*> AssetPack::find_type(AssetType type) const {
  std::vector<const AssetInfo*> result;
  if (!open_) return result;
  for (const AssetInfo& info : entries_) {
    if (info.type == type) result.push_back(&info);
  }
  if (!(header_.flags & kHeaderFlagSorted)) {
    std::sort(result.begin(), result.end(),
              [](const AssetInfo* a, const AssetInfo* b) { return a->path < b->path; });
  }
  return result;
}

bool AssetPack::owns(const AssetInfo& info) const noexcept {
  if (entries_.empty()) return false;
  const uintptr_t base = reinterpret_cast<uintptr_t>(entries_.data());
  const uintptr_t addr = reinterpret_cast<uintptr_t>(&info);
  const uintptr_t end = base + entries_.size() * sizeof(AssetInfo);
  if (addr < base || addr >= end) return false;
  return ((addr - base) % sizeof(AssetInfo)) == 0;
}

Status AssetPack::read_range(uint64_t offset, uint64_t length,
                             uint8_t* dst) const {
  if (!open_) {
    return Status::Error(ErrorCode::InvalidArgument, "pack is not open");
  }
  if (offset > header_.total_size || length > header_.total_size - offset) {
    return Status::Error(ErrorCode::OutOfBounds, "range exceeds pack size");
  }
  if (length == 0) return Status::Ok();
  if (dst == nullptr) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "destination buffer is null");
  }
  if (lazy_ != nullptr) {
    std::lock_guard<std::mutex> lock(lazy_->mutex);
    lazy_->file.clear();
    lazy_->file.seekg(static_cast<std::streamoff>(offset), std::ios::beg);
    if (!lazy_->file) {
      return Status::Error(ErrorCode::IoError, "cannot seek in pack file");
    }
    lazy_->file.read(reinterpret_cast<char*>(dst),
                     static_cast<std::streamsize>(length));
    if (!lazy_->file ||
        static_cast<uint64_t>(lazy_->file.gcount()) != length) {
      return Status::Error(ErrorCode::IoError, "short read from pack file");
    }
    return Status::Ok();
  }
  if (offset > bytes_.size() ||
      length > static_cast<uint64_t>(bytes_.size()) - offset) {
    return Status::Error(ErrorCode::OutOfBounds, "range exceeds pack size");
  }
  std::memcpy(dst, bytes_.data() + static_cast<size_t>(offset),
              static_cast<size_t>(length));
  return Status::Ok();
}

Status AssetPack::read(const AssetInfo& info, std::vector<uint8_t>& out) const {
  if (!open_) {
    return Status::Error(ErrorCode::InvalidArgument, "pack is not open");
  }
  if (!owns(info)) {
    return Status::Error(ErrorCode::InvalidArgument,
                         "AssetInfo does not belong to this pack");
  }
  std::vector<uint8_t> stored_lazy;
  const uint8_t* src = nullptr;
  if (lazy_ != nullptr) {
    if (info.stored_size > std::numeric_limits<size_t>::max()) {
      return Status::Error(ErrorCode::EntryTooLarge, "entry stored_size too large");
    }
    stored_lazy.resize(static_cast<size_t>(info.stored_size));
    if (!stored_lazy.empty()) {
      Status read_status =
          read_range(info.offset, info.stored_size, stored_lazy.data());
      if (!read_status.ok()) return read_status;
    }
    src = stored_lazy.data();
  } else {
    if (info.offset > bytes_.size() ||
        info.stored_size >
            static_cast<uint64_t>(bytes_.size()) - info.offset) {
      return Status::Error(ErrorCode::OutOfBounds,
                           "entry payload outside pack bounds");
    }
    src = bytes_.data() + static_cast<size_t>(info.offset);
  }
  std::vector<uint8_t> decoded;
  if (info.compression == Compression::Stored) {
    if (info.stored_size != info.raw_size) {
      return Status::Error(ErrorCode::SizeMismatch,
                           "stored entry stored_size != raw_size");
    }
    if (info.stored_size != 0) {
      decoded.assign(src, src + static_cast<size_t>(info.stored_size));
    }
  } else if (info.compression == Compression::Zlib) {
    if (info.raw_size > kMaxEntryRawSize) {
      return Status::Error(ErrorCode::EntryTooLarge, "entry raw_size exceeds 1 GiB limit");
    }
    const detail::InflateResult result =
        detail::zlib_decompress(src, static_cast<size_t>(info.stored_size),
                                static_cast<size_t>(info.raw_size), decoded);
    if (result.status != detail::InflateStatus::Ok) {
      if (result.status == detail::InflateStatus::SizeMismatch) {
        return Status::Error(ErrorCode::SizeMismatch,
                             "decompressed size differs from declared raw_size");
      }
      return Status::Error(ErrorCode::DecompressFailed,
                           "zlib decompression failed: " +
                               std::string(result.status == detail::InflateStatus::Truncated
                                               ? "truncated stream"
                                               : result.status ==
                                                         detail::InflateStatus::ChecksumMismatch
                                                     ? "adler32 checksum mismatch"
                                                     : "invalid stream"));
    }
  } else {
    return Status::Error(ErrorCode::UnsupportedCompression,
                         "unsupported entry compression");
  }
  if (decoded.size() != info.raw_size) {
    return Status::Error(ErrorCode::SizeMismatch,
                         "decoded payload size differs from raw_size");
  }
  const uint32_t actual_crc =
      crc32_ieee(decoded.empty() ? nullptr : decoded.data(), decoded.size());
  if (actual_crc != info.crc32) {
    return Status::Error(ErrorCode::ChecksumMismatch, "payload CRC-32 mismatch");
  }
  out = std::move(decoded);
  return Status::Ok();
}

Status AssetPack::read_path(std::string_view path, std::vector<uint8_t>& out,
                            const AssetInfo** info_out) const {
  if (info_out != nullptr) *info_out = nullptr;
  const AssetInfo* info = find(path);
  if (info == nullptr) {
    return Status::Error(ErrorCode::NotFound, "asset not found: " + std::string(path));
  }
  Status status = read(*info, out);
  if (status.ok() && info_out != nullptr) *info_out = info;
  return status;
}

bool AssetPack::built_with_system_zlib() noexcept {
#ifdef DGPACK_USE_SYSTEM_ZLIB
  return true;
#else
  return false;
#endif
}

}  // namespace dg::assets
