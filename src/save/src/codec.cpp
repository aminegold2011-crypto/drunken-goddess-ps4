#include "dg/save/codec.hpp"

#include <cstdio>
#include <utility>

namespace dg {
namespace save {

uint64_t fnv1a64(std::string_view bytes) {
    uint64_t hash = 14695981039346656037ull;
    for (unsigned char c : bytes) {
        hash ^= static_cast<uint64_t>(c);
        hash *= 1099511628211ull;
    }
    return hash;
}

namespace {

std::string hex_u64(uint64_t value) {
    char buf[17];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
    return std::string(buf, 16);
}

}  // namespace

std::string checksum_string(std::string_view canonical_payload) {
    return "fnv1a64:" + hex_u64(fnv1a64(canonical_payload));
}

Result<std::string> encode_envelope(const Envelope& env, bool pretty) {
    if (env.kind.empty()) {
        return Result<std::string>::failure(ErrorCode::InvalidEnvelope,
                                            "envelope kind must not be empty");
    }
    if (env.version < 1) {
        return Result<std::string>::failure(ErrorCode::InvalidEnvelope,
                                            "envelope version must be >= 1");
    }
    if (!env.payload.is_object()) {
        return Result<std::string>::failure(ErrorCode::InvalidEnvelope,
                                            "envelope payload must be a JSON object");
    }
    std::string canonical = dump_json(env.payload, false);
    Json root = Json::object();
    root.set("format", kEnvelopeFormat);
    root.set("kind", env.kind);
    root.set("version", env.version);
    root.set("payload", env.payload);
    root.set("checksum", checksum_string(canonical));
    return Result<std::string>::success(dump_json(root, pretty));
}

Result<Envelope> decode_envelope(std::string_view text) {
    auto parsed = parse_json(text);
    if (!parsed.ok()) {
        return Result<Envelope>::failure(parsed.error());
    }
    const Json& root = parsed.value();
    if (!root.is_object()) {
        return Result<Envelope>::failure(ErrorCode::InvalidEnvelope,
                                         "envelope root must be a JSON object");
    }
    const Json* format = root.find("format");
    if (!format || !format->is_string() || format->as_string() != kEnvelopeFormat) {
        return Result<Envelope>::failure(
            ErrorCode::InvalidEnvelope,
            std::string("missing or unsupported format tag (expected \"") + kEnvelopeFormat +
                "\")");
    }
    const Json* kind = root.find("kind");
    if (!kind || !kind->is_string() || kind->as_string().empty()) {
        return Result<Envelope>::failure(ErrorCode::InvalidEnvelope,
                                         "missing or invalid string field 'kind'");
    }
    const Json* version = root.find("version");
    if (!version || !version->is_integer()) {
        return Result<Envelope>::failure(ErrorCode::InvalidEnvelope,
                                         "missing or invalid integer field 'version'");
    }
    int64_t version_value = version->as_int();
    if (version_value < 1 || version_value > 1000000) {
        return Result<Envelope>::failure(ErrorCode::InvalidEnvelope,
                                         "envelope version out of range: " +
                                             std::to_string(version_value));
    }
    const Json* payload = root.find("payload");
    if (!payload || !payload->is_object()) {
        return Result<Envelope>::failure(ErrorCode::InvalidEnvelope,
                                         "missing or invalid object field 'payload'");
    }
    const Json* checksum = root.find("checksum");
    if (!checksum || !checksum->is_string()) {
        return Result<Envelope>::failure(ErrorCode::InvalidEnvelope,
                                         "missing or invalid string field 'checksum'");
    }
    std::string canonical = dump_json(*payload, false);
    std::string expected = checksum_string(canonical);
    if (checksum->as_string() != expected) {
        return Result<Envelope>::failure(
            ErrorCode::ChecksumMismatch,
            "payload checksum mismatch (expected " + expected + ", found " +
                checksum->as_string() + ")");
    }
    Envelope env;
    env.kind = kind->as_string();
    env.version = static_cast<int>(version_value);
    env.payload = *payload;
    return Result<Envelope>::success(std::move(env));
}

SaveCodec::SaveCodec(std::string kind, int current_version, ValidatorFn validator)
    : kind_(std::move(kind)),
      current_version_(current_version),
      validator_(std::move(validator)) {}

bool SaveCodec::register_migration(int from_version, MigrationFn fn) {
    if (from_version < 1 || from_version >= current_version_ || !fn) return false;
    migrations_[from_version] = std::move(fn);
    return true;
}

bool SaveCodec::has_migration(int from_version) const {
    return migrations_.find(from_version) != migrations_.end();
}

Result<std::string> SaveCodec::encode(const Json& payload, bool pretty) const {
    if (!payload.is_object()) {
        return Result<std::string>::failure(ErrorCode::ValidationFailed,
                                            "payload must be a JSON object");
    }
    if (validator_) {
        std::string error;
        if (!validator_(payload, error)) {
            return Result<std::string>::failure(
                ErrorCode::ValidationFailed,
                "payload validation failed: " + (error.empty() ? "unspecified error" : error));
        }
    }
    Envelope env;
    env.kind = kind_;
    env.version = current_version_;
    env.payload = payload;
    return encode_envelope(env, pretty);
}

Result<Json> SaveCodec::decode(std::string_view text) const {
    auto decoded = decode_envelope(text);
    if (!decoded.ok()) {
        return Result<Json>::failure(decoded.error());
    }
    const Envelope& env = decoded.value();
    if (env.kind != kind_) {
        return Result<Json>::failure(
            ErrorCode::KindMismatch,
            "expected kind \"" + kind_ + "\", found \"" + env.kind + "\"");
    }
    if (env.version > current_version_) {
        return Result<Json>::failure(
            ErrorCode::UnsupportedVersion,
            "file schema version " + std::to_string(env.version) +
                " is newer than supported version " + std::to_string(current_version_));
    }
    Json payload = env.payload;
    int version = env.version;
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

}  // namespace save
}  // namespace dg
