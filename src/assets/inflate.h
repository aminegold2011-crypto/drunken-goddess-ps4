// inflate.h - Internal zlib (RFC 1950) / DEFLATE (RFC 1951) decoder used by
// the dgpack reader. Not part of the public API.
#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace dg::assets::detail {

enum class InflateStatus {
  Ok = 0,
  InvalidStream,   // malformed zlib/deflate data or trailing bytes
  Truncated,       // input ended before the stream finished
  SizeMismatch,    // decoded output does not match expected_size
  ChecksumMismatch // Adler-32 trailer mismatch
};

struct InflateResult {
  InflateStatus status = InflateStatus::InvalidStream;
  size_t consumed = 0;  // input bytes consumed on success
};

// Decompress a zlib stream from [src, src + src_size) into `out`, requiring
// the decompressed length to equal exactly `expected_size`. Never reads or
// writes outside the given bounds and never emits more than expected_size
// bytes. On failure `out` is cleared.
//
// If DGPACK_USE_SYSTEM_ZLIB is defined at build time the platform zlib is used
// instead of the bundled clean-room decoder; the observable contract is the
// same (including rejecting trailing bytes and exact-size enforcement).
InflateResult zlib_decompress(const uint8_t* src, size_t src_size,
                              size_t expected_size, std::vector<uint8_t>& out);

}  // namespace dg::assets::detail
