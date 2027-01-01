// sha256.h - Self-contained SHA-256 helper used by the asset registry to
// verify pack/entry digests declared in the manifest. Internal to src/assets.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace dg::assets::detail {

class Sha256 {
 public:
  Sha256();

  void update(const void* data, size_t size);
  void update(std::string_view text) { update(text.data(), text.size()); }

  // Finalizes and returns the 32-byte digest. finish() may be called again and
  // returns the same digest.
  std::array<uint8_t, 32> finish();
  // Finalizes and returns 64 lowercase hex characters.
  std::string finish_hex();

 private:
  void block(const uint8_t* chunk);

  uint32_t state_[8];
  uint64_t total_bytes_;
  uint8_t buffer_[64];
  size_t buffer_size_;
  bool finished_;
  std::array<uint8_t, 32> digest_;
};

std::string sha256_hex(const void* data, size_t size);
std::string sha256_hex(std::string_view text);

}  // namespace dg::assets::detail
