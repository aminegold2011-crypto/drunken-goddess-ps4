// sha256.cpp - Self-contained SHA-256 (FIPS 180-4) for manifest digest checks.
#include "sha256.h"

#include <cstring>

namespace dg::assets::detail {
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

inline uint32_t rotr(uint32_t value, unsigned count) noexcept {
  return (value >> count) | (value << (32u - count));
}

std::string to_hex_lower(const uint8_t* data, size_t size) {
  static const char kHex[] = "0123456789abcdef";
  std::string out;
  out.reserve(size * 2);
  for (size_t i = 0; i < size; ++i) {
    out.push_back(kHex[data[i] >> 4]);
    out.push_back(kHex[data[i] & 0x0Fu]);
  }
  return out;
}

}  // namespace

Sha256::Sha256()
    : total_bytes_(0), buffer_size_(0), finished_(false), digest_{} {
  state_[0] = 0x6a09e667u;
  state_[1] = 0xbb67ae85u;
  state_[2] = 0x3c6ef372u;
  state_[3] = 0xa54ff53au;
  state_[4] = 0x510e527fu;
  state_[5] = 0x9b05688cu;
  state_[6] = 0x1f83d9abu;
  state_[7] = 0x5be0cd19u;
}

void Sha256::block(const uint8_t* chunk) {
  uint32_t words[64];
  for (int i = 0; i < 16; ++i) {
    words[i] = (static_cast<uint32_t>(chunk[i * 4]) << 24) |
               (static_cast<uint32_t>(chunk[i * 4 + 1]) << 16) |
               (static_cast<uint32_t>(chunk[i * 4 + 2]) << 8) |
               static_cast<uint32_t>(chunk[i * 4 + 3]);
  }
  for (int i = 16; i < 64; ++i) {
    const uint32_t s0 = rotr(words[i - 15], 7) ^ rotr(words[i - 15], 18) ^
                        (words[i - 15] >> 3);
    const uint32_t s1 = rotr(words[i - 2], 17) ^ rotr(words[i - 2], 19) ^
                        (words[i - 2] >> 10);
    words[i] = words[i - 16] + s0 + words[i - 7] + s1;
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
    const uint32_t temp1 = h + s1 + ch + kRoundConstants[i] + words[i];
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
  if (finished_ || size == 0) return;
  const uint8_t* bytes = static_cast<const uint8_t*>(data);
  total_bytes_ += static_cast<uint64_t>(size);
  while (size > 0) {
    const size_t space = sizeof(buffer_) - buffer_size_;
    const size_t take = size < space ? size : space;
    std::memcpy(buffer_ + buffer_size_, bytes, take);
    buffer_size_ += take;
    bytes += take;
    size -= take;
    if (buffer_size_ == sizeof(buffer_)) {
      block(buffer_);
      buffer_size_ = 0;
    }
  }
}

std::array<uint8_t, 32> Sha256::finish() {
  if (finished_) return digest_;
  const uint64_t bit_length = total_bytes_ * 8u;
  const uint8_t one = 0x80u;
  update(&one, 1);
  const uint8_t zero = 0x00u;
  while (buffer_size_ != 56) update(&zero, 1);
  uint8_t length_bytes[8];
  for (int i = 0; i < 8; ++i) {
    length_bytes[i] =
        static_cast<uint8_t>((bit_length >> (56 - i * 8)) & 0xFFu);
  }
  update(length_bytes, 8);
  for (int i = 0; i < 8; ++i) {
    digest_[static_cast<size_t>(i * 4)] =
        static_cast<uint8_t>((state_[i] >> 24) & 0xFFu);
    digest_[static_cast<size_t>(i * 4 + 1)] =
        static_cast<uint8_t>((state_[i] >> 16) & 0xFFu);
    digest_[static_cast<size_t>(i * 4 + 2)] =
        static_cast<uint8_t>((state_[i] >> 8) & 0xFFu);
    digest_[static_cast<size_t>(i * 4 + 3)] =
        static_cast<uint8_t>(state_[i] & 0xFFu);
  }
  finished_ = true;
  return digest_;
}

std::string Sha256::finish_hex() {
  const std::array<uint8_t, 32> digest = finish();
  return to_hex_lower(digest.data(), digest.size());
}

std::string sha256_hex(const void* data, size_t size) {
  Sha256 hasher;
  hasher.update(data, size);
  return hasher.finish_hex();
}

std::string sha256_hex(std::string_view text) {
  return sha256_hex(text.data(), text.size());
}

}  // namespace dg::assets::detail
