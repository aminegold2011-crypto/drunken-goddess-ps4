// Clean-room SHA-256 (FIPS 180-4) helpers used to verify the prepared movie
// pack digest and manifest integrity (task r21).
//
// Self-contained, dependency-free C++17; no platform crypto APIs are used so
// the same code runs on Windows/Linux hosts and the PS4 homebrew target.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace dg::runtime {

class Sha256 {
 public:
  Sha256();

  void update(const void* data, size_t size);
  void update(std::string_view text) { update(text.data(), text.size()); }

  // Finishes the digest and returns lowercase hex (64 characters). The object
  // must not be updated after calling finalHex(); call reset() to reuse it.
  std::string finalHex();

  void reset();

 private:
  void transform(const uint8_t block[64]);

  uint32_t state_[8];
  uint64_t bitCount_;
  uint8_t buffer_[64];
  size_t bufferSize_;
  bool finalized_;
};

// Convenience one-shot helpers returning lowercase hex.
std::string sha256Hex(const void* data, size_t size);
std::string sha256Hex(std::string_view text);

}  // namespace dg::runtime
