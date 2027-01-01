#include "sha256.h"

#include <cstring>

namespace dg::runtime {
namespace {

constexpr uint32_t kRoundConstants[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu,
    0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u,
    0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u,
    0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
    0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u,
    0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
    0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
    0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u,
    0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u, 0x1e376c08u,
    0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu,
    0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};

inline uint32_t rotr(uint32_t value, uint32_t bits) noexcept {
  return (value >> bits) | (value << (32u - bits));
}

}  // namespace

Sha256::Sha256() { reset(); }

void Sha256::reset() {
  state_[0] = 0x6a09e667u;
  state_[1] = 0xbb67ae85u;
  state_[2] = 0x3c6ef372u;
  state_[3] = 0xa54ff53au;
  state_[4] = 0x510e527fu;
  state_[5] = 0x9b05688cu;
  state_[6] = 0x1f83d9abu;
  state_[7] = 0x5be0cd19u;
  bitCount_ = 0;
  bufferSize_ = 0;
  finalized_ = false;
  std::memset(buffer_, 0, sizeof(buffer_));
}

void Sha256::transform(const uint8_t block[64]) {
  uint32_t w[64];
  for (int i = 0; i < 16; ++i) {
    w[i] = (static_cast<uint32_t>(block[i * 4 + 0]) << 24) |
           (static_cast<uint32_t>(block[i * 4 + 1]) << 16) |
           (static_cast<uint32_t>(block[i * 4 + 2]) << 8) |
           static_cast<uint32_t>(block[i * 4 + 3]);
  }
  for (int i = 16; i < 64; ++i) {
    const uint32_t s0 =
        rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
    const uint32_t s1 =
        rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
    w[i] = w[i - 16] + s0 + w[i - 7] + s1;
  }

  uint32_t a = state_[0];
  uint32_t b = state_[1];
  uint32_t c = state_[2];
  uint32_t d = state_[3];
  uint32_t e = state_[4];
  uint32_t f = state_[5];
  uint32_t g = state_[6];
  uint32_t h = state_[7];

  for (int i = 0; i < 64; ++i) {
    const uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
    const uint32_t ch = (e & f) ^ (~e & g);
    const uint32_t temp1 = h + s1 + ch + kRoundConstants[i] + w[i];
    const uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
    const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
    const uint32_t temp2 = s0 + maj;

    h = g;
    g = f;
    f = e;
    e = d + temp1;
    d = c;
    c = b;
    b = a;
    a = temp1 + temp2;
  }

  state_[0] += a;
  state_[1] += b;
  state_[2] += c;
  state_[3] += d;
  state_[4] += e;
  state_[5] += f;
  state_[6] += g;
  state_[7] += h;
}

void Sha256::update(const void* data, size_t size) {
  if (finalized_ || data == nullptr || size == 0) {
    return;
  }
  const auto* bytes = static_cast<const uint8_t*>(data);
  bitCount_ += static_cast<uint64_t>(size) * 8u;

  size_t offset = 0;
  if (bufferSize_ > 0) {
    const size_t take = (size < 64 - bufferSize_) ? size : (64 - bufferSize_);
    std::memcpy(buffer_ + bufferSize_, bytes, take);
    bufferSize_ += take;
    offset += take;
    if (bufferSize_ == 64) {
      transform(buffer_);
      bufferSize_ = 0;
    }
  }
  while (offset + 64 <= size) {
    transform(bytes + offset);
    offset += 64;
  }
  if (offset < size) {
    bufferSize_ = size - offset;
    std::memcpy(buffer_, bytes + offset, bufferSize_);
  }
}

std::string Sha256::finalHex() {
  if (!finalized_) {
    const uint64_t bits = bitCount_;
    uint8_t pad[72];
    std::memset(pad, 0, sizeof(pad));
    pad[0] = 0x80;
    const size_t padZeroBytes = (bufferSize_ < 56) ? (55 - bufferSize_)
                                                   : (119 - bufferSize_);
    const size_t padBlockBytes = 1 + padZeroBytes + 8;
    for (size_t i = 0; i < 8; ++i) {
      pad[padBlockBytes - 1 - i] = static_cast<uint8_t>(bits >> (8u * i));
    }
    // Feed padding manually so bitCount_ is not incremented again.
    const uint8_t* src = pad;
    size_t remaining = padBlockBytes;
    size_t pos = 0;
    if (bufferSize_ > 0) {
      const size_t take = (remaining < 64 - bufferSize_) ? remaining
                                                         : (64 - bufferSize_);
      std::memcpy(buffer_ + bufferSize_, src, take);
      bufferSize_ += take;
      pos += take;
      remaining -= take;
      if (bufferSize_ == 64) {
        transform(buffer_);
        bufferSize_ = 0;
      }
    }
    while (remaining >= 64) {
      transform(src + pos);
      pos += 64;
      remaining -= 64;
    }
    if (remaining > 0) {
      std::memcpy(buffer_, src + pos, remaining);
      bufferSize_ = remaining;
    }
    finalized_ = true;
  }

  static const char kHex[] = "0123456789abcdef";
  std::string out;
  out.resize(64);
  for (int i = 0; i < 8; ++i) {
    for (int nibble = 0; nibble < 8; ++nibble) {
      const uint32_t shift = static_cast<uint32_t>(28 - nibble * 4);
      out[static_cast<size_t>(i * 8 + nibble)] =
          kHex[(state_[i] >> shift) & 0x0Fu];
    }
  }
  return out;
}

std::string sha256Hex(const void* data, size_t size) {
  Sha256 hash;
  hash.update(data, size);
  return hash.finalHex();
}

std::string sha256Hex(std::string_view text) {
  return sha256Hex(text.data(), text.size());
}

}  // namespace dg::runtime
