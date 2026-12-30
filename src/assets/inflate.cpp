// inflate.cpp - Bundled clean-room zlib (RFC 1950) / DEFLATE (RFC 1951)
// decoder with an optional system zlib backend for dgpack.
#include "inflate.h"

#include <algorithm>
#include <cstring>

#ifdef DGPACK_USE_SYSTEM_ZLIB
#include <zlib.h>
#endif

namespace dg::assets::detail {

namespace {

#ifndef DGPACK_USE_SYSTEM_ZLIB

constexpr int kMaxBits = 15;
constexpr int kMaxHuffmanSymbols = 288;

constexpr uint16_t kLengthBase[29] = {
    3,  4,  5,  6,  7,  8,  9,  10, 11,  13,  15,  17,  19,  23, 27,
    31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
constexpr uint8_t kLengthExtra[29] = {0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2,
                                      2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
constexpr uint16_t kDistanceBase[30] = {
    1,    2,    3,    4,    5,    7,    9,    13,    17,    25,
    33,   49,   65,   97,   129,  193,  257,  385,   513,   769,
    1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
constexpr uint8_t kDistanceExtra[30] = {0, 0, 0, 0, 1, 1, 2, 2, 3,  3,  4,  4,  5,  5, 6,
                                        6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13};

// LSB-first bit reader over a bounded input buffer.
class BitReader {
 public:
  BitReader(const uint8_t* data, size_t size) : data_(data), size_(size) {}

  // Reads `count` bits (0..24) into value; returns false when input is exhausted.
  bool ReadBits(int count, uint32_t& value) {
    while (bits_ < count) {
      if (pos_ >= size_) return false;
      buf_ |= static_cast<uint64_t>(data_[pos_++]) << bits_;
      bits_ += 8;
    }
    const uint64_t mask = (count == 0) ? 0 : ((uint64_t{1} << count) - 1);
    value = static_cast<uint32_t>(buf_ & mask);
    buf_ >>= count;
    bits_ -= count;
    return true;
  }

  // Drops the partial byte at the current bit position (RFC 1951 3.2.4).
  void AlignToByte() {
    const int drop = bits_ & 7;
    buf_ >>= drop;
    bits_ -= drop;
  }

  // Reads one whole byte; caller must have aligned to a byte boundary first.
  bool ReadAlignedByte(uint8_t& value) {
    if (bits_ >= 8) {
      value = static_cast<uint8_t>(buf_ & 0xFFu);
      buf_ >>= 8;
      bits_ -= 8;
      return true;
    }
    if (pos_ >= size_) return false;
    value = data_[pos_++];
    return true;
  }

  size_t ConsumedBytes() const {
    return pos_ - static_cast<size_t>(bits_ / 8);
  }

 private:
  const uint8_t* data_;
  size_t size_;
  size_t pos_ = 0;
  uint64_t buf_ = 0;
  int bits_ = 0;
};

enum class SymResult { Ok, InvalidCode, Truncated };

struct Huffman {
  uint16_t count[kMaxBits + 1] = {0};
  uint16_t symbol[kMaxHuffmanSymbols] = {0};
  bool empty = true;
};

// Builds canonical Huffman decoding tables (puff-style). Oversubscribed code
// sets are rejected; incomplete sets are accepted because DEFLATE permits a
// single distance code with one bit length (and an unused distance alphabet).
bool BuildHuffman(Huffman& h, const uint8_t* lengths, int symbol_count) {
  if (symbol_count <= 0 || symbol_count > kMaxHuffmanSymbols) return false;
  std::memset(h.count, 0, sizeof(h.count));
  for (int i = 0; i < symbol_count; ++i) {
    if (lengths[i] > kMaxBits) return false;
    h.count[lengths[i]]++;
  }
  h.empty = (h.count[0] == symbol_count);
  int left = 1;
  for (int len = 1; len <= kMaxBits; ++len) {
    left <<= 1;
    left -= h.count[len];
    if (left < 0) return false;
  }
  uint16_t offsets[kMaxBits + 2];
  offsets[1] = 0;
  for (int len = 1; len <= kMaxBits; ++len) {
    offsets[len + 1] = static_cast<uint16_t>(offsets[len] + h.count[len]);
  }
  for (int sym = 0; sym < symbol_count; ++sym) {
    if (lengths[sym] != 0) {
      h.symbol[offsets[lengths[sym]]++] = static_cast<uint16_t>(sym);
    }
  }
  return true;
}

SymResult DecodeSymbol(BitReader& br, const Huffman& h, int& symbol) {
  if (h.empty) return SymResult::InvalidCode;
  int code = 0;
  int first = 0;
  int index = 0;
  for (int len = 1; len <= kMaxBits; ++len) {
    uint32_t bit = 0;
    if (!br.ReadBits(1, bit)) return SymResult::Truncated;
    code |= static_cast<int>(bit);
    const int count = h.count[len];
    if (code - first < count) {
      symbol = h.symbol[index + (code - first)];
      return SymResult::Ok;
    }
    index += count;
    first = (first + count) << 1;
    code <<= 1;
  }
  return SymResult::InvalidCode;
}

uint32_t Adler32(const uint8_t* data, size_t size) {
  constexpr uint32_t kMod = 65521;
  constexpr size_t kChunk = 5552;  // largest n with no modulo overflow in uint32
  uint32_t s1 = 1;
  uint32_t s2 = 0;
  size_t i = 0;
  while (i < size) {
    const size_t chunk = std::min<size_t>(size - i, kChunk);
    for (size_t k = 0; k < chunk; ++k) {
      s1 += data[i + k];
      s2 += s1;
    }
    s1 %= kMod;
    s2 %= kMod;
    i += chunk;
  }
  return (s2 << 16) | s1;
}

// Decodes one or more DEFLATE blocks into `out`, never exceeding expected_size.
InflateStatus DecodeDeflate(BitReader& br, size_t expected_size,
                            std::vector<uint8_t>& out, bool& truncated) {
  truncated = false;
  bool final_block = false;
  while (!final_block) {
    uint32_t bfinal = 0;
    uint32_t btype = 0;
    if (!br.ReadBits(1, bfinal) || !br.ReadBits(2, btype)) {
      truncated = true;
      return InflateStatus::InvalidStream;
    }
    final_block = (bfinal != 0);
    if (btype == 0) {
      // Stored (uncompressed) block.
      br.AlignToByte();
      uint8_t hdr[4];
      for (int i = 0; i < 4; ++i) {
        if (!br.ReadAlignedByte(hdr[i])) {
          truncated = true;
          return InflateStatus::InvalidStream;
        }
      }
      const uint16_t len = static_cast<uint16_t>(hdr[0]) |
                           static_cast<uint16_t>(static_cast<uint16_t>(hdr[1]) << 8);
      const uint16_t nlen = static_cast<uint16_t>(hdr[2]) |
                            static_cast<uint16_t>(static_cast<uint16_t>(hdr[3]) << 8);
      if (static_cast<uint16_t>(len ^ 0xFFFFu) != nlen) {
        return InflateStatus::InvalidStream;
      }
      if (out.size() + len > expected_size) return InflateStatus::SizeMismatch;
      for (uint16_t i = 0; i < len; ++i) {
        uint8_t byte = 0;
        if (!br.ReadAlignedByte(byte)) {
          truncated = true;
          return InflateStatus::InvalidStream;
        }
        out.push_back(byte);
      }
      continue;
    }
    if (btype == 3) return InflateStatus::InvalidStream;  // reserved

    Huffman litlen;
    Huffman dist;
    if (btype == 1) {
      uint8_t ll[288];
      uint8_t dl[32];
      for (int i = 0; i < 144; ++i) ll[i] = 8;
      for (int i = 144; i < 256; ++i) ll[i] = 9;
      for (int i = 256; i < 280; ++i) ll[i] = 7;
      for (int i = 280; i < 288; ++i) ll[i] = 8;
      std::memset(dl, 5, sizeof(dl));
      if (!BuildHuffman(litlen, ll, 288) || !BuildHuffman(dist, dl, 32)) {
        return InflateStatus::InvalidStream;
      }
    } else {
      // Dynamic Huffman block: read code length alphabet and literal/distance lengths.
      uint32_t hlit = 0;
      uint32_t hdist = 0;
      uint32_t hclen = 0;
      if (!br.ReadBits(5, hlit) || !br.ReadBits(5, hdist) ||
          !br.ReadBits(4, hclen)) {
        truncated = true;
        return InflateStatus::InvalidStream;
      }
      const int nlen = static_cast<int>(hlit) + 257;
      const int ndist = static_cast<int>(hdist) + 1;
      const int ncode = static_cast<int>(hclen) + 4;
      if (nlen > 286 || ndist > 32) return InflateStatus::InvalidStream;
      static const uint8_t kOrder[19] = {16, 17, 18, 0, 8,  7, 9,  6, 10, 5,
                                         11, 4,  12, 3, 13, 2, 14, 1, 15};
      uint8_t cl_lengths[19] = {0};
      for (int i = 0; i < ncode; ++i) {
        uint32_t v = 0;
        if (!br.ReadBits(3, v)) {
          truncated = true;
          return InflateStatus::InvalidStream;
        }
        cl_lengths[kOrder[i]] = static_cast<uint8_t>(v);
      }
      Huffman cl_h;
      if (!BuildHuffman(cl_h, cl_lengths, 19) || cl_h.empty) {
        return InflateStatus::InvalidStream;
      }
      uint8_t lengths[288 + 32] = {0};
      const int total = nlen + ndist;
      int idx = 0;
      while (idx < total) {
        int sym = 0;
        const SymResult sr = DecodeSymbol(br, cl_h, sym);
        if (sr != SymResult::Ok) {
          truncated = (sr == SymResult::Truncated);
          return InflateStatus::InvalidStream;
        }
        if (sym < 16) {
          lengths[idx++] = static_cast<uint8_t>(sym);
        } else if (sym == 16) {
          if (idx == 0) return InflateStatus::InvalidStream;
          uint32_t extra = 0;
          if (!br.ReadBits(2, extra)) {
            truncated = true;
            return InflateStatus::InvalidStream;
          }
          const int repeat = 3 + static_cast<int>(extra);
          if (idx + repeat > total) return InflateStatus::InvalidStream;
          const uint8_t prev = lengths[idx - 1];
          for (int r = 0; r < repeat; ++r) lengths[idx++] = prev;
        } else if (sym == 17) {
          uint32_t extra = 0;
          if (!br.ReadBits(3, extra)) {
            truncated = true;
            return InflateStatus::InvalidStream;
          }
          const int repeat = 3 + static_cast<int>(extra);
          if (idx + repeat > total) return InflateStatus::InvalidStream;
          for (int r = 0; r < repeat; ++r) lengths[idx++] = 0;
        } else if (sym == 18) {
          uint32_t extra = 0;
          if (!br.ReadBits(7, extra)) {
            truncated = true;
            return InflateStatus::InvalidStream;
          }
          const int repeat = 11 + static_cast<int>(extra);
          if (idx + repeat > total) return InflateStatus::InvalidStream;
          for (int r = 0; r < repeat; ++r) lengths[idx++] = 0;
        } else {
          return InflateStatus::InvalidStream;
        }
      }
      if (lengths[256] == 0) return InflateStatus::InvalidStream;  // no end-of-block
      if (!BuildHuffman(litlen, lengths, nlen) || litlen.empty) {
        return InflateStatus::InvalidStream;
      }
      if (!BuildHuffman(dist, lengths + nlen, ndist)) {
        return InflateStatus::InvalidStream;
      }
    }

    // Decode literal/length symbols until the end-of-block symbol (256).
    for (;;) {
      int sym = 0;
      const SymResult sr = DecodeSymbol(br, litlen, sym);
      if (sr == SymResult::Truncated) {
        truncated = true;
        return InflateStatus::InvalidStream;
      }
      if (sr == SymResult::InvalidCode) return InflateStatus::InvalidStream;
      if (sym < 256) {
        if (out.size() >= expected_size) return InflateStatus::SizeMismatch;
        out.push_back(static_cast<uint8_t>(sym));
        continue;
      }
      if (sym == 256) break;
      if (sym > 285) return InflateStatus::InvalidStream;
      const int lidx = sym - 257;
      uint32_t lextra = 0;
      if (kLengthExtra[lidx] != 0 &&
          !br.ReadBits(kLengthExtra[lidx], lextra)) {
        truncated = true;
        return InflateStatus::InvalidStream;
      }
      const size_t length = static_cast<size_t>(kLengthBase[lidx]) + lextra;
      int dsym = 0;
      const SymResult dsr = DecodeSymbol(br, dist, dsym);
      if (dsr == SymResult::Truncated) {
        truncated = true;
        return InflateStatus::InvalidStream;
      }
      if (dsr == SymResult::InvalidCode || dsym >= 30) {
        return InflateStatus::InvalidStream;
      }
      uint32_t dextra = 0;
      if (kDistanceExtra[dsym] != 0 &&
          !br.ReadBits(kDistanceExtra[dsym], dextra)) {
        truncated = true;
        return InflateStatus::InvalidStream;
      }
      const size_t distance = static_cast<size_t>(kDistanceBase[dsym]) + dextra;
      if (distance == 0 || distance > out.size()) {
        return InflateStatus::InvalidStream;
      }
      if (out.size() + length > expected_size) {
        return InflateStatus::SizeMismatch;
      }
      for (size_t i = 0; i < length; ++i) {
        const uint8_t byte = out[out.size() - distance];
        out.push_back(byte);
      }
    }
  }
  return InflateStatus::Ok;
}

InflateResult BuiltinZlibDecompress(const uint8_t* src, size_t src_size,
                                    size_t expected_size,
                                    std::vector<uint8_t>& out) {
  out.clear();
  if (src == nullptr || src_size < 2) return {InflateStatus::Truncated, 0};
  const uint8_t cmf = src[0];
  const uint8_t flg = src[1];
  if ((cmf & 0x0Fu) != 8) return {InflateStatus::InvalidStream, 0};  // not deflate
  if ((cmf >> 4) > 7) return {InflateStatus::InvalidStream, 0};      // window > 32 KiB
  if ((static_cast<uint32_t>(cmf) * 256u + flg) % 31u != 0) {
    return {InflateStatus::InvalidStream, 0};
  }
  if ((flg & 0x20u) != 0) return {InflateStatus::InvalidStream, 0};  // preset dict

  BitReader br(src + 2, src_size - 2);
  out.reserve(std::min<size_t>(expected_size, 1u << 16));
  bool truncated = false;
  InflateStatus st = DecodeDeflate(br, expected_size, out, truncated);
  if (st != InflateStatus::Ok) {
    out.clear();
    return {truncated ? InflateStatus::Truncated : st, 0};
  }
  // After the final block the stream is byte-aligned and ends with a
  // big-endian Adler-32 checksum of the uncompressed data.
  br.AlignToByte();
  uint8_t adler_bytes[4];
  for (int i = 0; i < 4; ++i) {
    if (!br.ReadAlignedByte(adler_bytes[i])) {
      out.clear();
      return {InflateStatus::Truncated, 0};
    }
  }
  const size_t consumed = br.ConsumedBytes();
  const size_t stream_len = src_size - 2;
  if (consumed != stream_len) {
    out.clear();
    return {InflateStatus::InvalidStream, consumed + 2};  // trailing bytes
  }
  if (out.size() != expected_size) {
    out.clear();
    return {InflateStatus::SizeMismatch, consumed + 2};
  }
  const uint32_t expected_adler =
      (static_cast<uint32_t>(adler_bytes[0]) << 24) |
      (static_cast<uint32_t>(adler_bytes[1]) << 16) |
      (static_cast<uint32_t>(adler_bytes[2]) << 8) |
      static_cast<uint32_t>(adler_bytes[3]);
  if (Adler32(out.data(), out.size()) != expected_adler) {
    out.clear();
    return {InflateStatus::ChecksumMismatch, consumed + 2};
  }
  return {InflateStatus::Ok, consumed + 2};
}

#else  // DGPACK_USE_SYSTEM_ZLIB

InflateResult SystemZlibDecompress(const uint8_t* src, size_t src_size,
                                   size_t expected_size,
                                   std::vector<uint8_t>& out) {
  out.clear();
  if (src == nullptr || src_size == 0) return {InflateStatus::Truncated, 0};
  if (src_size > 0xFFFFFFFFull || expected_size > 0xFFFFFFFFull) {
    return {InflateStatus::InvalidStream, 0};
  }
  z_stream zs{};
  zs.next_in = const_cast<Bytef*>(reinterpret_cast<const Bytef*>(src));
  zs.avail_in = static_cast<uInt>(src_size);
  if (inflateInit(&zs) != Z_OK) return {InflateStatus::InvalidStream, 0};

  std::vector<uint8_t> result;
  result.reserve(std::min<size_t>(expected_size, 1u << 20));
  uint8_t chunk[16384];
  InflateStatus st = InflateStatus::Ok;
  for (;;) {
    zs.next_out = chunk;
    zs.avail_out = sizeof(chunk);
    const int rc = inflate(&zs, Z_NO_FLUSH);
    const size_t produced = sizeof(chunk) - zs.avail_out;
    if (result.size() + produced > expected_size) {
      st = InflateStatus::SizeMismatch;
      break;
    }
    result.insert(result.end(), chunk, chunk + produced);
    if (rc == Z_STREAM_END) break;
    if (rc == Z_OK) {
      if (zs.avail_in == 0 && produced == 0) {
        st = InflateStatus::Truncated;
        break;
      }
      continue;
    }
    if (rc == Z_BUF_ERROR) {
      st = (zs.avail_in == 0) ? InflateStatus::Truncated
                              : InflateStatus::InvalidStream;
      break;
    }
    st = InflateStatus::InvalidStream;
    break;
  }
  const uInt remaining_in = zs.avail_in;
  const size_t total_in = static_cast<size_t>(zs.total_in);
  inflateEnd(&zs);
  if (st != InflateStatus::Ok) return {st, total_in};
  if (remaining_in != 0) return {InflateStatus::InvalidStream, total_in};
  if (result.size() != expected_size) {
    return {InflateStatus::SizeMismatch, total_in};
  }
  out = std::move(result);
  return {InflateStatus::Ok, total_in};
}

#endif  // DGPACK_USE_SYSTEM_ZLIB

}  // namespace

InflateResult zlib_decompress(const uint8_t* src, size_t src_size,
                              size_t expected_size, std::vector<uint8_t>& out) {
#ifdef DGPACK_USE_SYSTEM_ZLIB
  return SystemZlibDecompress(src, src_size, expected_size, out);
#else
  return BuiltinZlibDecompress(src, src_size, expected_size, out);
#endif
}

}  // namespace dg::assets::detail
