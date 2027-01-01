// Versioned, checksummed JSON save envelope and schema-migration codec.
// Part of the clean-room PS4 port persistence layer (task d09).
#pragma once

#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <string_view>

#include "dg/save/error.hpp"
#include "dg/save/json.hpp"

namespace dg {
namespace save {

constexpr const char* kEnvelopeFormat = "drunken-goddess-save";

// Logical file contents, independent of the on-disk envelope layout.
struct Envelope {
    std::string kind;  // "settings" or a gameplay save kind
    int version = 0;   // payload schema version, >= 1
    Json payload;      // JSON object interpreted according to kind + version
};

// FNV-1a 64-bit over the canonical (compact, key-sorted) payload serialization.
// Detects accidental corruption only; it is not an anti-tamper signature.
uint64_t fnv1a64(std::string_view bytes);
std::string checksum_string(std::string_view canonical_payload);

// On-disk envelope:
// {
//   "format": "drunken-goddess-save",
//   "kind": "<kind>",
//   "version": <schema version>,
//   "payload": { ... },
//   "checksum": "fnv1a64:<16 lowercase hex digits>"
// }
Result<std::string> encode_envelope(const Envelope& env, bool pretty = true);
Result<Envelope> decode_envelope(std::string_view text);

// Migration step payload version N -> N+1. Returns false with an error message
// to abort the load (never write a partially migrated payload).
using MigrationFn = std::function<bool(Json& payload, std::string& error)>;

// Validates payload shape/types for the codec's current schema version.
using ValidatorFn = std::function<bool(const Json& payload, std::string& error)>;

class SaveCodec {
public:
    SaveCodec(std::string kind, int current_version, ValidatorFn validator = {});

    const std::string& kind() const { return kind_; }
    int current_version() const { return current_version_; }

    // Registers the step from_version -> from_version + 1. Returns false if
    // from_version is outside [1, current_version - 1] or fn is empty.
    // Registering the same from_version again replaces the previous hook.
    bool register_migration(int from_version, MigrationFn fn);
    bool has_migration(int from_version) const;

    // Validates payload, then encodes a current-version envelope.
    Result<std::string> encode(const Json& payload, bool pretty = true) const;

    // Parses and checksums the envelope, rejects newer versions, applies
    // sequential migrations to current_version, then validates the payload.
    Result<Json> decode(std::string_view text) const;

private:
    std::string kind_;
    int current_version_ = 1;
    ValidatorFn validator_;
    std::map<int, MigrationFn> migrations_;
};

}  // namespace save
}  // namespace dg
