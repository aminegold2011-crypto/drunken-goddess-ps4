#include "boot_harness/trace_json.h"

#include <cstdio>

namespace dg::boot_harness::detail {

// ---------------------------------------------------------------------------
// SHA-256
// ---------------------------------------------------------------------------

namespace {

const std::uint32_t kSha256K[64] = {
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

inline std::uint32_t rotr(std::uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }

}  // namespace

Sha256::Sha256() {
    state_[0] = 0x6a09e667u;
    state_[1] = 0xbb67ae85u;
    state_[2] = 0x3c6ef372u;
    state_[3] = 0xa54ff53au;
    state_[4] = 0x510e527fu;
    state_[5] = 0x9b05688cu;
    state_[6] = 0x1f83d9abu;
    state_[7] = 0x5be0cd19u;
}

void Sha256::block(const std::uint8_t* chunk) {
    std::uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
        w[i] = (static_cast<std::uint32_t>(chunk[i * 4]) << 24) |
               (static_cast<std::uint32_t>(chunk[i * 4 + 1]) << 16) |
               (static_cast<std::uint32_t>(chunk[i * 4 + 2]) << 8) |
               static_cast<std::uint32_t>(chunk[i * 4 + 3]);
    }
    for (int i = 16; i < 64; ++i) {
        const std::uint32_t s0 =
            rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
        const std::uint32_t s1 =
            rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    std::uint32_t a = state_[0], b = state_[1], c = state_[2], d = state_[3];
    std::uint32_t e = state_[4], f = state_[5], g = state_[6], h = state_[7];
    for (int i = 0; i < 64; ++i) {
        const std::uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        const std::uint32_t ch = (e & f) ^ ((~e) & g);
        const std::uint32_t t1 = h + S1 + ch + kSha256K[i] + w[i];
        const std::uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        const std::uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        const std::uint32_t t2 = S0 + maj;
        h = g;
        g = f;
        f = e;
        e = d + t1;
        d = c;
        c = b;
        b = a;
        a = t1 + t2;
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

void Sha256::update(const void* data, std::size_t size) {
    if (finished_) return;
    const auto* bytes = static_cast<const std::uint8_t*>(data);
    total_bytes_ += size;
    while (size > 0) {
        const std::size_t take = (buffer_size_ + size <= 64) ? size : (64 - buffer_size_);
        for (std::size_t i = 0; i < take; ++i) buffer_[buffer_size_ + i] = bytes[i];
        buffer_size_ += take;
        bytes += take;
        size -= take;
        if (buffer_size_ == 64) {
            block(buffer_);
            buffer_size_ = 0;
        }
    }
}

std::array<std::uint8_t, 32> Sha256::finish() {
    if (finished_) return digest_;
    const std::uint64_t bit_len = total_bytes_ * 8u;
    std::uint8_t pad = 0x80;
    update(&pad, 1);
    const std::uint8_t zero = 0x00;
    while (buffer_size_ != 56) update(&zero, 1);
    std::uint8_t len_be[8];
    for (int i = 0; i < 8; ++i) {
        len_be[i] = static_cast<std::uint8_t>(bit_len >> (56 - 8 * i));
    }
    update(len_be, 8);
    for (int i = 0; i < 8; ++i) {
        digest_[static_cast<std::size_t>(i * 4)] =
            static_cast<std::uint8_t>(state_[i] >> 24);
        digest_[static_cast<std::size_t>(i * 4 + 1)] =
            static_cast<std::uint8_t>(state_[i] >> 16);
        digest_[static_cast<std::size_t>(i * 4 + 2)] =
            static_cast<std::uint8_t>(state_[i] >> 8);
        digest_[static_cast<std::size_t>(i * 4 + 3)] = static_cast<std::uint8_t>(state_[i]);
    }
    finished_ = true;
    return digest_;
}

std::string Sha256::finish_hex() {
    const auto digest = finish();
    static const char* kHex = "0123456789abcdef";
    std::string out;
    out.reserve(64);
    for (std::uint8_t byte : digest) {
        out.push_back(kHex[byte >> 4]);
        out.push_back(kHex[byte & 0x0f]);
    }
    return out;
}

std::string sha256_hex(std::string_view text) {
    Sha256 sha;
    sha.update(text);
    return sha.finish_hex();
}

// ---------------------------------------------------------------------------
// Canonical JSON
// ---------------------------------------------------------------------------

namespace {

void append_u_escape(std::string& out, unsigned long cp) {
    static const char* kHex = "0123456789abcdef";
    char buf[7] = {'\\', 'u', '0', '0', '0', '0', '\0'};
    buf[2] = kHex[(cp >> 12) & 0xf];
    buf[3] = kHex[(cp >> 8) & 0xf];
    buf[4] = kHex[(cp >> 4) & 0xf];
    buf[5] = kHex[cp & 0xf];
    out.append(buf, 6);
}

}  // namespace

std::string escape_json_string(std::string_view text) {
    std::string out;
    out.reserve(text.size() + 8);
    std::size_t i = 0;
    while (i < text.size()) {
        const unsigned char c = static_cast<unsigned char>(text[i]);
        if (c < 0x80) {
            switch (c) {
                case '"': out += "\\\""; break;
                case '\\': out += "\\\\"; break;
                case '\b': out += "\\b"; break;
                case '\f': out += "\\f"; break;
                case '\n': out += "\\n"; break;
                case '\r': out += "\\r"; break;
                case '\t': out += "\\t"; break;
                default:
                    if (c < 0x20) {
                        append_u_escape(out, c);
                    } else {
                        out.push_back(static_cast<char>(c));
                    }
            }
            ++i;
            continue;
        }
        // Decode one UTF-8 sequence.
        unsigned long cp = 0xFFFD;
        std::size_t len = 1;
        if ((c & 0xE0) == 0xC0 && i + 1 < text.size() &&
            (static_cast<unsigned char>(text[i + 1]) & 0xC0) == 0x80) {
            cp = ((c & 0x1F) << 6) | (static_cast<unsigned char>(text[i + 1]) & 0x3F);
            len = 2;
            if (cp < 0x80) cp = 0xFFFD;
        } else if ((c & 0xF0) == 0xE0 && i + 2 < text.size() &&
                   (static_cast<unsigned char>(text[i + 1]) & 0xC0) == 0x80 &&
                   (static_cast<unsigned char>(text[i + 2]) & 0xC0) == 0x80) {
            cp = ((c & 0x0F) << 12) |
                 ((static_cast<unsigned char>(text[i + 1]) & 0x3F) << 6) |
                 (static_cast<unsigned char>(text[i + 2]) & 0x3F);
            len = 3;
            if (cp < 0x800 || (cp >= 0xD800 && cp <= 0xDFFF)) cp = 0xFFFD;
        } else if ((c & 0xF8) == 0xF0 && i + 3 < text.size() &&
                   (static_cast<unsigned char>(text[i + 1]) & 0xC0) == 0x80 &&
                   (static_cast<unsigned char>(text[i + 2]) & 0xC0) == 0x80 &&
                   (static_cast<unsigned char>(text[i + 3]) & 0xC0) == 0x80) {
            cp = ((c & 0x07) << 18) |
                 ((static_cast<unsigned char>(text[i + 1]) & 0x3F) << 12) |
                 ((static_cast<unsigned char>(text[i + 2]) & 0x3F) << 6) |
                 (static_cast<unsigned char>(text[i + 3]) & 0x3F);
            len = 4;
            if (cp < 0x10000 || cp > 0x10FFFF) cp = 0xFFFD;
        }
        i += len;
        if (cp <= 0xFFFF) {
            append_u_escape(out, cp);
        } else {
            const unsigned long v = cp - 0x10000;
            append_u_escape(out, 0xD800 + (v >> 10));
            append_u_escape(out, 0xDC00 + (v & 0x3FF));
        }
    }
    return out;
}

JVal JVal::str(std::string value) {
    JVal v;
    v.kind = Kind::String;
    v.s = std::move(value);
    return v;
}

JVal JVal::integer(long long value) {
    JVal v;
    v.kind = Kind::Int;
    v.i = value;
    return v;
}

JVal JVal::boolean(bool value) {
    JVal v;
    v.kind = Kind::Bool;
    v.b = value;
    return v;
}

JVal JVal::array(std::vector<JVal> items) {
    JVal v;
    v.kind = Kind::Array;
    v.arr = std::move(items);
    return v;
}

JVal JVal::object(std::map<std::string, JVal> items) {
    JVal v;
    v.kind = Kind::Object;
    v.obj = std::move(items);
    return v;
}

std::string JVal::dump() const {
    switch (kind) {
        case Kind::String:
            return "\"" + escape_json_string(s) + "\"";
        case Kind::Int:
            return std::to_string(i);
        case Kind::Bool:
            return b ? "true" : "false";
        case Kind::Array: {
            std::string out = "[";
            for (std::size_t k = 0; k < arr.size(); ++k) {
                if (k > 0) out.push_back(',');
                out += arr[k].dump();
            }
            out.push_back(']');
            return out;
        }
        case Kind::Object: {
            std::string out = "{";
            bool first = true;
            for (const auto& entry : obj) {
                if (!first) out.push_back(',');
                first = false;
                out += "\"" + escape_json_string(entry.first) + "\":" + entry.second.dump();
            }
            out.push_back('}');
            return out;
        }
    }
    return "null";
}

std::string dump_object(const std::map<std::string, JVal>& fields) {
    return JVal::object(fields).dump();
}

std::string ascii_lower(std::string text) {
    for (char& c : text) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    return text;
}

}  // namespace dg::boot_harness::detail
