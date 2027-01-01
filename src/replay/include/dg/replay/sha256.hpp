// Self-contained SHA-256 (FIPS 180-4) used for stable replay trace hashes.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace dg::replay {

class Sha256 {
public:
    Sha256();

    void update(const void* data, std::size_t size);
    void update(std::string_view text) { update(text.data(), text.size()); }
    // Finalizes and returns the 32-byte digest. The object must not be reused.
    std::array<std::uint8_t, 32> finish();
    // Finalizes and returns 64 lowercase hex characters.
    std::string finish_hex();

private:
    void block(const std::uint8_t* chunk);

    std::uint32_t state_[8];
    std::uint64_t total_bytes_;
    std::uint8_t buffer_[64];
    std::size_t buffer_size_;
    bool finished_;
    std::array<std::uint8_t, 32> digest_;
};

std::string sha256_hex(std::string_view data);
std::string to_hex_lower(const std::uint8_t* data, std::size_t size);

} // namespace dg::replay
