// DGRS clean-room binary save envelope, schema codec and atomic store.
// Reconciled with task b08's proposed clean-room PS4 format (see
// docs/architecture/persistence_b08.md). DGRS is NOT compatible with any
// original UE save container; it only frames our own JSON payloads.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>

#include "dg/save/codec.hpp"
#include "dg/save/error.hpp"
#include "dg/save/json.hpp"
#include "dg/save/store.hpp"

namespace dg {
namespace save {

constexpr const char* kDgrsMagic = "DGRS";
constexpr uint16_t kDgrsEnvelopeVersion = 1;
constexpr uint16_t kDgrsPayloadEncodingJson = 1;

// magic[4] + envelope_version u16 + payload_encoding u16 + payload_length u32
// + payload_crc32 u32 + payload_sha256[32]
constexpr size_t kDgrsHeaderSize = 48;
constexpr uint32_t kDgrsMaxPayloadBytes = 64u * 1024u * 1024u;

// CRC-32/ISO-HDLC (polynomial 0xEDB88320, reflected, init/final 0xFFFFFFFF).
uint32_t crc32_ieee(std::string_view bytes);

// SHA-256 (FIPS 180-4) over arbitrary bytes.
std::array<uint8_t, 32> sha256_bytes(std::string_view bytes);
std::string sha256_hex(std::string_view bytes);
std::string bytes_to_hex(std::string_view bytes);

// Frames a JSON object (UTF-8 JSON serialized deterministically) in a DGRS
// binary envelope. payload must be a JSON object (ErrorCode::InvalidEnvelope).
Result<std::string> encode_dgrs(const Json& payload, bool pretty = false);

struct DgrsFile {
    uint16_t envelope_version = kDgrsEnvelopeVersion;
    uint16_t payload_encoding = kDgrsPayloadEncodingJson;
    uint32_t payload_crc32 = 0;
    std::string payload_sha256_hex;
    Json payload;
};

// Validates header magic, envelope version, encoding, exact payload length,
// CRC32, SHA-256 and parses the JSON payload object.
Result<DgrsFile> decode_dgrs(std::string_view bytes);

// Schema-aware codec over DGRS files. The JSON payload carries an integer
// top-level "schemaVersion" field (the clean-room equivalent of b08's
// SaveDataVersion/systemDataVersion). encode() injects schemaVersion when
// absent and rejects a mismatching value; decode() gates migrations on it,
// sets schemaVersion after each migration step, then runs the validator.
class DgrsCodec {
public:
    DgrsCodec(std::string name, int current_version, ValidatorFn validator = {});

    const std::string& name() const { return name_; }
    int current_version() const { return current_version_; }

    // Registers step from_version -> from_version + 1. Same contract as
    // SaveCodec::register_migration.
    bool register_migration(int from_version, MigrationFn fn);
    bool has_migration(int from_version) const;

    // Returns DGRS-encoded bytes. Payload must be an object; schemaVersion is
    // injected (current version) when absent and must match when present.
    Result<std::string> encode(const Json& payload, bool pretty = false) const;

    // Decodes DGRS bytes, applies sequential migrations and validates.
    Result<Json> decode(std::string_view bytes) const;

private:
    std::string name_;
    int current_version_ = 1;
    ValidatorFn validator_;
    std::map<int, MigrationFn> migrations_;
};

// Atomic DGRS file store with the same backup/quarantine/versioning policy as
// SaveStore (d09): valid previous primary -> <path>.bak; corrupt files ->
// <path>.corrupt / <path>.bak.corrupt; newer schema -> UnsupportedNewerVersion
// with files left byte-identical; temp file is "<path>.tmp".
class DgrsStore {
public:
    DgrsStore(DgrsCodec codec, std::string primary_path, StoreOptions options = {});

    LoadOutcome load(const Json& defaults) const;
    Result<void> save(const Json& payload) const;

    const std::string& primary_path() const { return primary_path_; }
    std::string backup_path() const { return primary_path_ + ".bak"; }
    std::string quarantine_path() const { return primary_path_ + ".corrupt"; }
    const DgrsCodec& codec() const { return codec_; }

private:
    DgrsCodec codec_;
    std::string primary_path_;
    StoreOptions options_;
};

}  // namespace save
}  // namespace dg
