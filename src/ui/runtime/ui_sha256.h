// Small dependency-free SHA-256 + binary file reader shared by the host UI
// asset/font libraries (task p69). Header-only so any host target can verify
// downloaded/extracted original asset bytes against committed manifests.
#pragma once

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

namespace dg::ui {

namespace sha256_detail {

class Sha256 {
public:
    Sha256()
    {
        static constexpr uint32_t kInit[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u,
                                              0xa54ff53au, 0x510e527fu, 0x9b05688cu,
                                              0x1f83d9abu, 0x5be0cd19u};
        std::memcpy(state_, kInit, sizeof(state_));
    }

    void update(const uint8_t* data, std::size_t size)
    {
        total_ += size;
        while (size > 0) {
            const std::size_t take = std::min(size, sizeof(buffer_) - buf_len_);
            std::memcpy(buffer_ + buf_len_, data, take);
            buf_len_ += take;
            data += take;
            size -= take;
            if (buf_len_ == sizeof(buffer_)) {
                block(buffer_);
                buf_len_ = 0;
            }
        }
    }

    std::string finish_hex()
    {
        if (!finished_) {
            const uint64_t bits = total_ * 8u;
            const uint8_t pad = 0x80u;
            update(&pad, 1);
            uint8_t zero = 0;
            while (buf_len_ != 56) {
                update(&zero, 1);
            }
            uint8_t len_be[8];
            for (int i = 0; i < 8; ++i) {
                len_be[7 - i] = static_cast<uint8_t>((bits >> (i * 8)) & 0xFFu);
            }
            update(len_be, 8);
            for (int i = 0; i < 8; ++i) {
                digest_[i * 4 + 0] = static_cast<uint8_t>((state_[i] >> 24) & 0xFFu);
                digest_[i * 4 + 1] = static_cast<uint8_t>((state_[i] >> 16) & 0xFFu);
                digest_[i * 4 + 2] = static_cast<uint8_t>((state_[i] >> 8) & 0xFFu);
                digest_[i * 4 + 3] = static_cast<uint8_t>(state_[i] & 0xFFu);
            }
            finished_ = true;
        }
        static constexpr char kHex[] = "0123456789abcdef";
        std::string out(64, '0');
        for (int i = 0; i < 32; ++i) {
            out[static_cast<std::size_t>(i * 2)] = kHex[digest_[i] >> 4];
            out[static_cast<std::size_t>(i * 2 + 1)] = kHex[digest_[i] & 0x0Fu];
        }
        return out;
    }

private:
    static uint32_t rotr(uint32_t x, uint32_t n) { return (x >> n) | (x << (32 - n)); }

    void block(const uint8_t* chunk)
    {
        static constexpr uint32_t k[64] = {
            0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u,
            0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
            0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u, 0xe49b69c1u, 0xefbe4786u,
            0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
            0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
            0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
            0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u, 0xa2bfe8a1u, 0xa81a664bu,
            0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
            0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au,
            0x5b9cca4fu, 0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
            0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};
        uint32_t w[64];
        for (int i = 0; i < 16; ++i) {
            w[i] = (static_cast<uint32_t>(chunk[i * 4]) << 24) |
                   (static_cast<uint32_t>(chunk[i * 4 + 1]) << 16) |
                   (static_cast<uint32_t>(chunk[i * 4 + 2]) << 8) |
                   static_cast<uint32_t>(chunk[i * 4 + 3]);
        }
        for (int i = 16; i < 64; ++i) {
            const uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = state_[0], b = state_[1], c = state_[2], d = state_[3];
        uint32_t e = state_[4], f = state_[5], g = state_[6], h = state_[7];
        for (int i = 0; i < 64; ++i) {
            const uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            const uint32_t ch = (e & f) ^ (~e & g);
            const uint32_t temp1 = h + s1 + ch + k[i] + w[i];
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

    uint32_t state_[8]{};
    uint8_t buffer_[64]{};
    std::size_t buf_len_ = 0;
    uint64_t total_ = 0;
    bool finished_ = false;
    uint8_t digest_[32]{};
};

}  // namespace sha256_detail

inline std::string sha256_hex(const uint8_t* data, std::size_t size)
{
    sha256_detail::Sha256 h;
    h.update(data, size);
    return h.finish_hex();
}

inline std::string sha256_hex(const std::vector<uint8_t>& bytes)
{
    return sha256_hex(bytes.data(), bytes.size());
}

inline bool read_file_bytes(const std::string& path, std::vector<uint8_t>* out)
{
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        return false;
    }
    in.seekg(0, std::ios::end);
    const std::streamoff size = in.tellg();
    if (size < 0) {
        return false;
    }
    in.seekg(0, std::ios::beg);
    out->resize(static_cast<std::size_t>(size));
    if (size > 0) {
        in.read(reinterpret_cast<char*>(out->data()), size);
        if (!in) {
            return false;
        }
    }
    return true;
}

}  // namespace dg::ui
