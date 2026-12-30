#include "dg/save/dgrs.hpp"

#include <cstring>
#include <utility>
#include <vector>

#include "dg/save/save_io.hpp"

namespace dg {
namespace save {

namespace {

uint16_t read_u16_le(const unsigned char* p) {
    return static_cast<uint16_t>(static_cast<uint16_t>(p[0]) |
                                 (static_cast<uint16_t>(p[1]) << 8));
}

uint32_t read_u32_le(const unsigned char* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) | (static_cast<uint32_t>(p[3]) << 24);
}

void append_u16_le(std::string& out, uint16_t v) {
    out.push_back(static_cast<char>(v & 0xFFu));
    out.push_back(static_cast<char>((v >> 8) & 0xFFu));
}

void append_u32_le(std::string& out, uint32_t v) {
    out.push_back(static_cast<char>(v & 0xFFu));
    out.push_back(static_cast<char>((v >> 8) & 0xFFu));
    out.push_back(static_cast<char>((v >> 16) & 0xFFu));
    out.push_back(static_cast<char>((v >> 24) & 0xFFu));
}

std::string hex_u32(uint32_t value) {
    static const char* digits = "0123456789abcdef";
    std::string out(8, '0');
    for (int i = 7; i >= 0; --i) {
        out[static_cast<size_t>(i)] = digits[value & 0xFu];
        value >>= 4;
    }
    return out;
}

inline uint32_t rotr(uint32_t x, uint32_t n) { return (x >> n) | (x << (32u - n)); }

}  // namespace

std::string bytes_to_hex(std::string_view bytes) {
    static const char* digits = "0123456789abcdef";
    std::string out;
    out.resize(bytes.size() * 2);
    for (size_t i = 0; i < bytes.size(); ++i) {
        unsigned char c = static_cast<unsigned char>(bytes[i]);
        out[i * 2] = digits[c >> 4];
        out[i * 2 + 1] = digits[c & 0x0Fu];
    }
    return out;
}

uint32_t crc32_ieee(std::string_view bytes) {
    static const std::array<uint32_t, 256> table = []() {
        std::array<uint32_t, 256> t{};
        for (uint32_t i = 0; i < 256; ++i) {
            uint32_t c = i;
            for (int k = 0; k < 8; ++k) {
                c = (c & 1u) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
            }
            t[i] = c;
        }
        return t;
    }();
    uint32_t crc = 0xFFFFFFFFu;
    for (unsigned char c : bytes) {
        crc = table[(crc ^ c) & 0xFFu] ^ (crc >> 8);
    }
    return crc ^ 0xFFFFFFFFu;
}

std::array<uint8_t, 32> sha256_bytes(std::string_view bytes) {
    static const uint32_t k[64] = {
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

    uint32_t h[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
                     0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};

    const uint64_t bit_len = static_cast<uint64_t>(bytes.size()) * 8u;
    std::string msg(bytes);
    msg.push_back(static_cast<char>(0x80));
    while ((msg.size() % 64) != 56) msg.push_back('\0');
    for (int i = 7; i >= 0; --i) {
        msg.push_back(static_cast<char>((bit_len >> (i * 8)) & 0xFFu));
    }

    for (size_t chunk = 0; chunk < msg.size(); chunk += 64) {
        uint32_t w[64];
        const unsigned char* p = reinterpret_cast<const unsigned char*>(msg.data() + chunk);
        for (int i = 0; i < 16; ++i) {
            w[i] = (static_cast<uint32_t>(p[i * 4]) << 24) |
                   (static_cast<uint32_t>(p[i * 4 + 1]) << 16) |
                   (static_cast<uint32_t>(p[i * 4 + 2]) << 8) |
                   static_cast<uint32_t>(p[i * 4 + 3]);
        }
        for (int i = 16; i < 64; ++i) {
            uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6],
                 hh = h[7];
        for (int i = 0; i < 64; ++i) {
            uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            uint32_t ch = (e & f) ^ ((~e) & g);
            uint32_t temp1 = hh + s1 + ch + k[i] + w[i];
            uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
            uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
            uint32_t temp2 = s0 + maj;
            hh = g;
            g = f;
            f = e;
            e = d + temp1;
            d = c;
            c = b;
            b = a;
            a = temp1 + temp2;
        }
        h[0] += a;
        h[1] += b;
        h[2] += c;
        h[3] += d;
        h[4] += e;
        h[5] += f;
        h[6] += g;
        h[7] += hh;
    }

    std::array<uint8_t, 32> out{};
    for (int i = 0; i < 8; ++i) {
        out[static_cast<size_t>(i * 4)] = static_cast<uint8_t>((h[i] >> 24) & 0xFFu);
        out[static_cast<size_t>(i * 4 + 1)] = static_cast<uint8_t>((h[i] >> 16) & 0xFFu);
        out[static_cast<size_t>(i * 4 + 2)] = static_cast<uint8_t>((h[i] >> 8) & 0xFFu);
        out[static_cast<size_t>(i * 4 + 3)] = static_cast<uint8_t>(h[i] & 0xFFu);
    }
    return out;
}

std::string sha256_hex(std::string_view bytes) {
    const auto digest = sha256_bytes(bytes);
    return bytes_to_hex(std::string_view(reinterpret_cast<const char*>(digest.data()),
                                         digest.size()));
}

Result<std::string> encode_dgrs(const Json& payload, bool pretty) {
    if (!payload.is_object()) {
        return Result<std::string>::failure(ErrorCode::InvalidEnvelope,
                                            "DGRS payload must be a JSON object");
    }
    const std::string body = dump_json(payload, pretty);
    if (static_cast<uint64_t>(body.size()) > static_cast<uint64_t>(kDgrsMaxPayloadBytes)) {
        return Result<std::string>::failure(
            ErrorCode::InvalidEnvelope,
            "DGRS payload exceeds maximum size (" + std::to_string(kDgrsMaxPayloadBytes) +
                " bytes)");
    }
    const uint32_t crc = crc32_ieee(body);
    const auto digest = sha256_bytes(body);

    std::string out;
    out.reserve(kDgrsHeaderSize + body.size());
    out.append(kDgrsMagic, 4);
    append_u16_le(out, kDgrsEnvelopeVersion);
    append_u16_le(out, kDgrsPayloadEncodingJson);
    append_u32_le(out, static_cast<uint32_t>(body.size()));
    append_u32_le(out, crc);
    out.append(reinterpret_cast<const char*>(digest.data()), digest.size());
    out.append(body);
    return Result<std::string>::success(std::move(out));
}

Result<DgrsFile> decode_dgrs(std::string_view bytes) {
    if (bytes.size() < kDgrsHeaderSize) {
        return Result<DgrsFile>::failure(
            ErrorCode::InvalidEnvelope,
            "truncated DGRS header (" + std::to_string(bytes.size()) + " bytes, need " +
                std::to_string(kDgrsHeaderSize) + ")");
    }
    const unsigned char* p = reinterpret_cast<const unsigned char*>(bytes.data());
    if (std::memcmp(bytes.data(), kDgrsMagic, 4) != 0) {
        return Result<DgrsFile>::failure(ErrorCode::InvalidEnvelope,
                                         "bad DGRS magic (expected \"DGRS\")");
    }
    const uint16_t env_version = read_u16_le(p + 4);
    if (env_version == 0) {
        return Result<DgrsFile>::failure(ErrorCode::InvalidEnvelope,
                                         "DGRS envelope version must be >= 1");
    }
    if (env_version > kDgrsEnvelopeVersion) {
        return Result<DgrsFile>::failure(
            ErrorCode::UnsupportedVersion,
            "DGRS envelope version " + std::to_string(env_version) +
                " is newer than supported version " +
                std::to_string(kDgrsEnvelopeVersion));
    }
    const uint16_t encoding = read_u16_le(p + 6);
    if (encoding != kDgrsPayloadEncodingJson) {
        return Result<DgrsFile>::failure(
            ErrorCode::InvalidEnvelope,
            "unsupported DGRS payload encoding " + std::to_string(encoding) +
                " (expected 1 = JSON UTF-8)");
    }
    const uint32_t payload_len = read_u32_le(p + 8);
    if (payload_len > kDgrsMaxPayloadBytes) {
        return Result<DgrsFile>::failure(
            ErrorCode::InvalidEnvelope,
            "DGRS payload exceeds maximum allowed size (" +
                std::to_string(kDgrsMaxPayloadBytes) + " bytes)");
    }
    const size_t available = bytes.size() - kDgrsHeaderSize;
    if (static_cast<uint64_t>(payload_len) != static_cast<uint64_t>(available)) {
        return Result<DgrsFile>::failure(
            ErrorCode::ParseError,
            "DGRS payload length mismatch: header says " + std::to_string(payload_len) +
                " bytes, file has " + std::to_string(available) + " bytes");
    }
    const uint32_t stored_crc = read_u32_le(p + 12);
    const std::string_view body = bytes.substr(kDgrsHeaderSize, payload_len);

    const uint32_t computed_crc = crc32_ieee(body);
    if (computed_crc != stored_crc) {
        return Result<DgrsFile>::failure(
            ErrorCode::ChecksumMismatch,
            "DGRS CRC32 mismatch (expected " + hex_u32(computed_crc) + ", found " +
                hex_u32(stored_crc) + ")");
    }
    const auto computed_sha = sha256_bytes(body);
    const std::string_view stored_sha(bytes.data() + 16, 32);
    const std::string_view computed_sha_view(
        reinterpret_cast<const char*>(computed_sha.data()), computed_sha.size());
    if (computed_sha_view != stored_sha) {
        return Result<DgrsFile>::failure(
            ErrorCode::ChecksumMismatch,
            "DGRS SHA-256 mismatch (expected " + bytes_to_hex(computed_sha_view) +
                ", found " + bytes_to_hex(stored_sha) + ")");
    }
    auto parsed = parse_json(body);
    if (!parsed.ok()) {
        return Result<DgrsFile>::failure(parsed.error());
    }
    if (!parsed.value().is_object()) {
        return Result<DgrsFile>::failure(ErrorCode::InvalidEnvelope,
                                         "DGRS JSON payload must be an object");
    }
    DgrsFile file;
    file.envelope_version = env_version;
    file.payload_encoding = encoding;
    file.payload_crc32 = stored_crc;
    file.payload_sha256_hex = bytes_to_hex(stored_sha);
    file.payload = parsed.take();
    return Result<DgrsFile>::success(std::move(file));
}

DgrsCodec::DgrsCodec(std::string name, int current_version, ValidatorFn validator)
    : name_(std::move(name)),
      current_version_(current_version),
      validator_(std::move(validator)) {}

bool DgrsCodec::register_migration(int from_version, MigrationFn fn) {
    if (from_version < 1 || from_version >= current_version_ || !fn) return false;
    migrations_[from_version] = std::move(fn);
    return true;
}

bool DgrsCodec::has_migration(int from_version) const {
    return migrations_.find(from_version) != migrations_.end();
}

Result<std::string> DgrsCodec::encode(const Json& payload, bool pretty) const {
    if (!payload.is_object()) {
        return Result<std::string>::failure(ErrorCode::ValidationFailed,
                                            "payload must be a JSON object");
    }
    Json framed = payload;
    if (const Json* version = framed.find("schemaVersion")) {
        if (!version->is_integer()) {
            return Result<std::string>::failure(ErrorCode::ValidationFailed,
                                                "schemaVersion must be an integer");
        }
        if (version->as_int() != static_cast<int64_t>(current_version_)) {
            return Result<std::string>::failure(
                ErrorCode::ValidationFailed,
                "schemaVersion " + std::to_string(version->as_int()) +
                    " does not match codec current version " +
                    std::to_string(current_version_));
        }
    } else {
        framed.set("schemaVersion", current_version_);
    }
    if (validator_) {
        std::string error;
        if (!validator_(framed, error)) {
            return Result<std::string>::failure(
                ErrorCode::ValidationFailed,
                "payload validation failed: " + (error.empty() ? "unspecified error" : error));
        }
    }
    return encode_dgrs(framed, pretty);
}

Result<Json> DgrsCodec::decode(std::string_view bytes) const {
    auto decoded = decode_dgrs(bytes);
    if (!decoded.ok()) {
        return Result<Json>::failure(decoded.error());
    }
    Json payload = decoded.value().payload;
    const Json* version_field = payload.find("schemaVersion");
    if (!version_field || !version_field->is_integer()) {
        return Result<Json>::failure(ErrorCode::InvalidEnvelope,
                                     "missing or invalid integer payload field 'schemaVersion'");
    }
    const int64_t version_value = version_field->as_int();
    if (version_value < 1 || version_value > 1000000) {
        return Result<Json>::failure(
            ErrorCode::InvalidEnvelope,
            "payload schemaVersion out of range: " + std::to_string(version_value));
    }
    if (version_value > static_cast<int64_t>(current_version_)) {
        return Result<Json>::failure(
            ErrorCode::UnsupportedVersion,
            "file schema version " + std::to_string(version_value) +
                " is newer than supported version " + std::to_string(current_version_));
    }
    int version = static_cast<int>(version_value);
    while (version < current_version_) {
        auto it = migrations_.find(version);
        if (it == migrations_.end()) {
            return Result<Json>::failure(
                ErrorCode::MigrationMissing,
                "no migration registered from schema version " + std::to_string(version) +
                    " to " + std::to_string(version + 1));
        }
        std::string error;
        if (!it->second(payload, error)) {
            return Result<Json>::failure(
                ErrorCode::MigrationFailed,
                "migration from schema version " + std::to_string(version) + " failed: " +
                    (error.empty() ? "unspecified error" : error));
        }
        ++version;
        payload.set("schemaVersion", version);
    }
    if (validator_) {
        std::string error;
        if (!validator_(payload, error)) {
            return Result<Json>::failure(
                ErrorCode::ValidationFailed,
                "payload validation failed: " + (error.empty() ? "unspecified error" : error));
        }
    }
    return Result<Json>::success(std::move(payload));
}

DgrsStore::DgrsStore(DgrsCodec codec, std::string primary_path, StoreOptions options)
    : codec_(std::move(codec)),
      primary_path_(std::move(primary_path)),
      options_(options) {}

LoadOutcome DgrsStore::load(const Json& defaults) const {
    LoadOutcome out;
    out.payload = defaults;
    out.used_defaults = true;

    FileReadResult primary = read_file(primary_path_, options_.max_file_bytes);

    // Case 1: primary is missing.
    if (primary.code == ErrorCode::NotFound) {
        if (!options_.enable_backup) {
            out.status = LoadStatus::DefaultsFileMissing;
            out.detail = "file not found (backup disabled): " + primary_path_;
            return out;
        }
        FileReadResult bak = read_file(backup_path(), options_.max_file_bytes);
        if (bak.code == ErrorCode::NotFound) {
            out.status = LoadStatus::DefaultsFileMissing;
            out.detail = "primary and backup not found";
            return out;
        }
        if (!bak.ok()) {
            out.status = LoadStatus::IoFailure;
            out.error = bak.code;
            out.detail = "primary missing; backup read failed: " + bak.detail;
            return out;
        }
        auto decoded = codec_.decode(bak.bytes);
        if (decoded.ok()) {
            out.payload = decoded.take();
            out.used_defaults = false;
            out.status = LoadStatus::RecoveredFromBackup;
            out.error = ErrorCode::Ok;
            std::string detail = "primary missing; recovered from backup";
            auto encoded = codec_.encode(out.payload, options_.pretty);
            if (!encoded.ok()) {
                detail += "; failed to re-encode recovered payload: " +
                          encoded.error().message;
            } else {
                auto written = atomic_write_file(primary_path_, encoded.value());
                if (!written.ok()) {
                    detail += "; failed to rewrite primary: " + written.error().message;
                } else {
                    detail += " and rewrote primary";
                }
            }
            out.detail = detail;
            return out;
        }
        if (decoded.error().code == ErrorCode::UnsupportedVersion) {
            out.status = LoadStatus::UnsupportedNewerVersion;
            out.error = ErrorCode::UnsupportedVersion;
            out.detail = "primary missing; backup is newer than supported: " +
                         decoded.error().message;
            return out;
        }
        auto quarantined = rename_replace(backup_path(), backup_path() + ".corrupt");
        out.status = LoadStatus::DefaultsAfterCorruption;
        out.error = decoded.error().code;
        out.detail = "primary missing; backup invalid (" + decoded.error().message + ")";
        if (quarantined.ok()) {
            out.detail += "; quarantined backup to " + backup_path() + ".corrupt";
        } else {
            out.detail += "; failed to quarantine backup: " + quarantined.error().message;
        }
        return out;
    }

    // Case 2: primary exists but cannot be read.
    if (!primary.ok()) {
        out.status = LoadStatus::IoFailure;
        out.error = primary.code;
        out.detail = "primary read failed: " + primary.detail;
        return out;
    }

    // Case 3: primary decoded successfully.
    auto decoded = codec_.decode(primary.bytes);
    if (decoded.ok()) {
        out.payload = decoded.take();
        out.used_defaults = false;
        out.status = LoadStatus::Loaded;
        out.error = ErrorCode::Ok;
        return out;
    }
    if (decoded.error().code == ErrorCode::UnsupportedVersion) {
        out.status = LoadStatus::UnsupportedNewerVersion;
        out.error = ErrorCode::UnsupportedVersion;
        out.detail = decoded.error().message + " (file left untouched)";
        return out;
    }

    // Case 4: primary is corrupt -> quarantine it, then try the backup.
    Error primary_error = decoded.error();
    std::string detail;
    auto quarantined = rename_replace(primary_path_, quarantine_path());
    if (quarantined.ok()) {
        detail = "quarantined corrupt primary to " + quarantine_path();
    } else {
        detail = "failed to quarantine corrupt primary: " + quarantined.error().message;
    }
    detail += "; primary error: " + primary_error.message;

    if (options_.enable_backup) {
        FileReadResult bak = read_file(backup_path(), options_.max_file_bytes);
        if (bak.ok()) {
            auto bak_decoded = codec_.decode(bak.bytes);
            if (bak_decoded.ok()) {
                out.payload = bak_decoded.take();
                out.used_defaults = false;
                out.status = LoadStatus::RecoveredFromBackup;
                out.error = ErrorCode::Ok;
                std::string d = detail + "; recovered from backup";
                auto encoded = codec_.encode(out.payload, options_.pretty);
                if (!encoded.ok()) {
                    d += "; failed to re-encode recovered payload: " +
                         encoded.error().message;
                } else {
                    auto written = atomic_write_file(primary_path_, encoded.value());
                    if (!written.ok()) {
                        d += "; failed to rewrite primary: " + written.error().message;
                    } else {
                        d += " and rewrote primary";
                    }
                }
                out.detail = d;
                return out;
            }
            if (bak_decoded.error().code == ErrorCode::UnsupportedVersion) {
                out.status = LoadStatus::UnsupportedNewerVersion;
                out.error = ErrorCode::UnsupportedVersion;
                out.detail = detail + "; backup is newer than supported: " +
                             bak_decoded.error().message;
                return out;
            }
            detail += "; backup invalid (" + bak_decoded.error().message + ")";
            auto qb = rename_replace(backup_path(), backup_path() + ".corrupt");
            if (qb.ok()) {
                detail += "; quarantined backup to " + backup_path() + ".corrupt";
            } else {
                detail += "; failed to quarantine backup: " + qb.error().message;
            }
        } else if (bak.code == ErrorCode::NotFound) {
            detail += "; no backup available";
        } else {
            detail += "; backup read failed: " + bak.detail;
        }
    } else {
        detail += "; backup disabled";
    }

    out.status = LoadStatus::DefaultsAfterCorruption;
    out.error = primary_error.code;
    out.detail = detail;
    return out;
}

Result<void> DgrsStore::save(const Json& payload) const {
    auto encoded = codec_.encode(payload, options_.pretty);
    if (!encoded.ok()) {
        return Result<void>::failure(encoded.error());
    }

    if (options_.enable_backup && path_exists(primary_path_)) {
        FileReadResult previous = read_file(primary_path_, options_.max_file_bytes);
        if (previous.ok()) {
            auto previous_decoded = codec_.decode(previous.bytes);
            // Only rotate a valid, current-compatible primary over the backup.
            if (previous_decoded.ok()) {
                auto bak = atomic_write_file(backup_path(), previous.bytes);
                if (!bak.ok()) {
                    return Result<void>::failure(
                        ErrorCode::IoError,
                        "backup rotation failed: " + bak.error().message);
                }
            }
        } else if (previous.code != ErrorCode::NotFound) {
            return Result<void>::failure(
                ErrorCode::IoError,
                "backup rotation failed: " + previous.detail);
        }
    }

    return atomic_write_file(primary_path_, encoded.value());
}

}  // namespace save
}  // namespace dg
